"""Shared account and unit permissions for all application APIs."""
UNITS = ("Kdo Z", "Ambos", "Bivio", "Canale")
COMMAND_ROLE = "Kp Kdt"


def account(user):
    if not user.is_authenticated:
        return None
    from .models import Detachment
    detachment = Detachment.objects.filter(user=user).first()
    if detachment:
        return {'role': 'zug', 'unit': detachment.name, 'isDetachment': True,
                'visibleUnits': [detachment.name]}
    groups = set(user.groups.values_list("name", flat=True))
    if COMMAND_ROLE in groups:
        return {"role": "kp", "unit": None, 'visibleUnits': [*UNITS, *Detachment.objects.filter(visible_kp=True).values_list('name', flat=True)]}
    assigned = groups.intersection(UNITS)
    if len(assigned) == 1:
        return {"role": "zug", "unit": assigned.pop()}
    if user.is_staff:
        return {"role": "admin", "unit": None, 'visibleUnits': list(Detachment.objects.filter(visible_admin=True).values_list('name', flat=True))}
    return None


def readable_units(role):
    if role and role["role"] in ('kp', 'admin'):
        return tuple(role.get('visibleUnits', UNITS if role['role'] == 'kp' else ()))
    if role and role["role"] == "zug":
        return (role["unit"],)
    return ()


def writable_units(role):
    return (role["unit"],) if role and role["role"] == "zug" else ()


def map_access(role, user=None):
    units = readable_units(role)
    if not units:
        return (), ()
    writable = ("General",) if role["role"] == "kp" else () if role['role'] == 'admin' else unit_layers(role["unit"])
    shared = not role.get('isDetachment') and role['role'] != 'admin'
    map_units = tuple(dict.fromkeys((*UNITS, *units))) if shared else units
    readable = (*(('General',) if shared else ()), *(layer for unit in map_units for layer in unit_layers(unit)))
    imports = (*(('kadas:General',) if shared else ()), *(f"kadas:{unit}" for unit in map_units))
    names = ("GRID", "Referenz", "BLEM", *imports,
             *(name for layer in readable for name in layer_names(layer)))
    if user is not None:
        from .map_layers import access
        custom_readable, custom_writable = access(role,user)
        names = (*names,*custom_readable)
        writable = (*writable,*custom_writable)
    return names, writable


def unit_layers(unit):
    return tuple(f"{prefix}:{unit}" for prefix in ("myRED", "myBlue"))


def canonical_layer(layer):
    if layer == "Kp gemeinsam":
        return "General"
    if layer in UNITS:
        return f"myRED:{layer}"
    return layer


def layer_names(layer):
    if layer == "General":
        return ("General", "Kp gemeinsam")
    if layer.startswith("myRED:"):
        return (layer, layer.removeprefix("myRED:"))
    return (layer,)
