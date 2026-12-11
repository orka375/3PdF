"""One private, immutable file library and folder tree shared by all app accounts."""
import logging
import unicodedata
from uuid import UUID, uuid4

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadhandler import FileUploadHandler, StopUpload
from django.db import IntegrityError, transaction
from django.http import FileResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_http_methods

from .features import payload_for
from .models import SharedFile, SharedFolder, Rapport, RapportPoint
from .permissions import account
from .planning import Denied

logger = logging.getLogger(__name__)


def storage():
    return FileSystemStorage(location=settings.PDF3_SHARE_ROOT)


def identifier(value):
    if not isinstance(value, str):
        raise ValueError('Ungültige ID.')
    return UUID(value)


def clean_name(value, limit):
    if not isinstance(value, str):
        raise ValueError('Bitte einen Namen eingeben.')
    value = unicodedata.normalize('NFC', value.strip())
    if (not value or len(value) > limit or value in ('.', '..')
            or any(char in '/\\' or unicodedata.category(char).startswith('C') for char in value)):
        raise ValueError(f'Ungültiger Name: maximal {limit} Zeichen, keine Pfad- oder Steuerzeichen.')
    return value


def folder_for(value, *, lock=False):
    if value in (None, ''):
        return None
    rows = SharedFolder.objects.select_for_update() if lock else SharedFolder.objects
    return rows.get(pk=identifier(value))


def path_for(folder):
    path = []
    while folder is not None:
        path.append({'id': str(folder.id), 'name': folder.name})
        folder = folder.parent
    return list(reversed(path))


def record(row):
    result = {'id': str(row.id), 'name': row.name, 'createdAt': row.created_at.isoformat(),
              'createdBy': row.created_by.get_username() if row.created_by else 'Gelöschtes Konto'}
    if isinstance(row, SharedFile):
        result['size'] = row.size
        result['folderId'] = str(row.folder_id) if row.folder_id else ''
    return result


def listing(folder, user):
    return {'folder': str(folder.id) if folder else '', 'path': path_for(folder),
            'folders': [record(row) for row in SharedFolder.objects.filter(parent=folder).select_related('created_by')],
            'files': [record(row) for row in SharedFile.objects.filter(folder=folder).select_related('created_by')],
            'canDelete': user.is_staff, 'maxFileBytes': settings.PDF3_SHARE_MAX_FILE_BYTES}


class UploadLimit(FileUploadHandler):
    """Abort oversized uploads before Django writes an unlimited temporary file."""
    def __init__(self, request):
        super().__init__(request)
        self.total = 0
        self.count = 0

    def new_file(self, *args, **kwargs):
        super().new_file(*args, **kwargs)
        self.count += 1
        if self.count > 1:
            self.request.share_upload_error = 'Pro Anfrage ist genau eine Datei zulässig.'
            raise StopUpload(connection_reset=False)

    def receive_data_chunk(self, raw_data, start):
        self.total += len(raw_data)
        if self.total > settings.PDF3_SHARE_MAX_FILE_BYTES:
            self.request.share_upload_error = 'Die Datei ist grösser als 50 MB.'
            raise StopUpload(connection_reset=False)
        return raw_data

    def file_complete(self, file_size):
        return None


def discard_file(key):
    try:
        storage().delete(key)
    except OSError:
        logger.exception('Verwaiste Share-Datei konnte nicht entfernt werden: %s', key)


@never_cache
@require_http_methods(['GET', 'POST'])
@csrf_exempt
def files_api(request):
    # Install the upload limit before CSRF validation accesses request.POST.
    # The inner view still enforces CSRF for every mutation.
    role = account(request.user)
    if not role or role.get('isDetachment'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'POST' and request.content_type == 'multipart/form-data':
        if int(request.META.get('CONTENT_LENGTH') or 0) > settings.PDF3_SHARE_MAX_FILE_BYTES + 1024 * 1024:
            return JsonResponse({'error': 'Die Upload-Anfrage ist zu gross (maximal 50 MB pro Datei).'}, status=413)
        request.upload_handlers.insert(0, UploadLimit(request))
    return protected_api(request)


@csrf_protect
def protected_api(request):
    stored_key = None
    try:
        if request.method == 'GET':
            return JsonResponse(listing(folder_for(request.GET.get('folder')), request.user))
        if request.content_type == 'multipart/form-data':
            uploads = request.FILES.getlist('file')
            if getattr(request, 'share_upload_error', None):
                return JsonResponse({'error': request.share_upload_error}, status=413)
            if len(uploads) != 1 or set(request.FILES) != {'file'}:
                raise ValueError('Bitte genau eine Datei auswählen.')
            upload = uploads[0]
            name = clean_name(upload.name, 200)
            if upload.size > settings.PDF3_SHARE_MAX_FILE_BYTES:
                return JsonResponse({'error': 'Die Datei ist grösser als 50 MB.'}, status=413)
            with transaction.atomic():
                point = None
                if request.POST.get('rapportPoint'):
                    from .rapport_files import prepare_point_upload
                    folder, point = prepare_point_upload(request.POST['rapportPoint'], request.user)
                else:
                    folder = folder_for(request.POST.get('folder'), lock=True)
                file_id = uuid4()
                stored_key = storage().save(file_id.hex, upload)
                row = SharedFile.objects.create(id=file_id, folder=folder, name=name, storage_key=stored_key,
                                                size=upload.size, created_by=request.user, rapport_point=point)
                result = {'file': record(row)}
                if point:
                    from .rapports import point_record, report_record
                    result.update(point=point_record(point), report=report_record(point.rapport))
            stored_key = None
            return JsonResponse(result, status=201)

        payload = payload_for(request)
        action = payload.get('action')
        with transaction.atomic():
            if action == 'create_folder':
                parent = folder_for(payload.get('folder'), lock=True)
                if len(path_for(parent)) >= 30:
                    raise ValueError('Maximal 30 Ordnerebenen sind zulässig.')
                name = clean_name(payload.get('name'), 160)
                row = SharedFolder.objects.create(parent=parent, name=name, name_key=name.casefold(), created_by=request.user)
                return JsonResponse({'folder': record(row)}, status=201)
            if action in ('delete_file', 'delete_folder'):
                if not request.user.is_staff:
                    return JsonResponse({'error': 'Nur die Administration darf Dateien und leere Ordner löschen.'}, status=403)
                pk = identifier(payload.get('id'))
                if action == 'delete_file':
                    row = SharedFile.objects.select_for_update().get(pk=pk)
                    key = row.storage_key
                    row.delete()
                    transaction.on_commit(lambda: discard_file(key))
                else:
                    # Match rapport uploads' lock order when SET_NULL updates the report.
                    list(Rapport.objects.select_for_update().filter(files_folder_id=pk))
                    row = SharedFolder.objects.select_for_update().get(pk=pk)
                    if row.folders.exists() or row.files.exists():
                        return JsonResponse({'error': 'Nur leere Ordner können gelöscht werden.'}, status=409)
                    row.delete()
                return JsonResponse({'deleted': str(pk)})
        raise ValueError('Unbekannte Aktion. Dateien und Ordner können nicht bearbeitet werden.')
    except (SharedFolder.DoesNotExist, SharedFile.DoesNotExist, Rapport.DoesNotExist, RapportPoint.DoesNotExist):
        return JsonResponse({'error': 'Datei oder Ordner nicht gefunden. Bitte die Ansicht aktualisieren.'}, status=404)
    except Denied as error:
        return JsonResponse({'error': str(error)}, status=403)
    except IntegrityError:
        return JsonResponse({'error': 'Dieser Ordnername ist hier bereits vorhanden. Bitte die Ansicht aktualisieren.'}, status=409)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)
    except OSError:
        logger.exception('Share-Datei konnte nicht gespeichert werden')
        return JsonResponse({'error': 'Die Datei konnte nicht gespeichert werden. Bitte erneut versuchen.'}, status=503)
    finally:
        if stored_key is not None:
            discard_file(stored_key)


@never_cache
@require_http_methods(['GET'])
def download(request, identifier):
    role = account(request.user)
    if not role or role.get('isDetachment'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    try:
        row = SharedFile.objects.get(pk=identifier)
        response = FileResponse(storage().open(row.storage_key, 'rb'), as_attachment=True,
                                filename=row.name, content_type='application/octet-stream')
        response['X-Content-Type-Options'] = 'nosniff'
        response['Content-Security-Policy'] = "sandbox; default-src 'none'"
        return response
    except (SharedFile.DoesNotExist, FileNotFoundError):
        return JsonResponse({'error': 'Datei nicht gefunden.'}, status=404)
