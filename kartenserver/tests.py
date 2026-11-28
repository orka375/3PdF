import json
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase

from .models import Karteneintrag, Person


class BackendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for role in ("Kdo Z", "Ambos", "Bivio", "Canale", "Kp Kdt", "unassigned", "admin"):
            user = User.objects.create_user(username=role, password="test", is_staff=role == "admin")
            if role not in ("unassigned", "admin"):
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            cls.users[role] = user
        cls.own = Person.objects.create(unit="Ambos", name="Eigene Person")
        cls.other = Person.objects.create(unit="Bivio", name="Andere Person")

    def login(self, role="Ambos"):
        self.client.force_login(self.users[role])

    def post(self, payload):
        return self.client.post("/api/people/", json.dumps(payload), content_type="application/json")

    def change(self, person=None, **values):
        person = person or self.own
        return {"id": str(person.id), "version": person.version, "name": person.name,
                "rank": "Wm", "role": "Grfhr", "location": "Bei Truppe", "comment": "", **values}

    def test_read_access_matrix(self):
        self.assertEqual(self.client.get("/api/people/").status_code, 403)
        for role, names in (("Ambos", ["Eigene Person"]), ("Bivio", ["Andere Person"]),
                            ("Kdo Z", []), ("Canale", []),
                            ("Kp Kdt", ["Eigene Person", "Andere Person"])):
            with self.subTest(role=role):
                self.login(role)
                response = self.client.get("/api/people/")
                self.assertEqual(response.status_code, 200)
                self.assertCountEqual([p["name"] for p in response.json()], names)
        for role in ("unassigned", "admin"):
            self.login(role)
            self.assertEqual(self.client.get("/api/people/").status_code, 403)

    def test_create_update_and_delete(self):
        self.login()
        identifier = str(uuid4())
        response = self.post({"changes": [{"id": identifier, "name": " Neu "}]})
        self.assertEqual(response.status_code, 200)
        person = Person.objects.get(pk=identifier)
        self.assertEqual((person.name, person.unit, person.version), ("Neu", "Ambos", 1))
        self.assertEqual(person.created_by, self.users["Ambos"])
        response = self.post({"changes": [self.change(person, name="Geändert")]})
        self.assertEqual(response.status_code, 200)
        person.refresh_from_db()
        self.assertEqual((person.name, person.version, person.updated_by), ("Geändert", 2, self.users["Ambos"]))
        self.assertIn("updatedAt", response.json()[0])
        self.assertEqual(self.post({"deletes": [{"id": identifier, "version": 2}]}).status_code, 200)
        self.assertFalse(Person.objects.filter(pk=identifier).exists())

    def test_command_and_admin_cannot_write(self):
        for role in ("Kp Kdt", "admin", "unassigned"):
            self.login(role)
            self.assertEqual(self.post({"changes": [self.change()]}).status_code, 403)

    def test_assignment_roundtrip_and_validation(self):
        self.login()
        response = self.post({"changes": [self.change(assignment="Patr 12", location="Urlaub", comment="Beibehalten")]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["assignment"], "Patr 12")
        self.own.refresh_from_db()
        self.assertEqual(self.own.assignment, "Patr 12")
        self.assertEqual(self.post({"changes": [self.change(assignment="x" * 121)]}).status_code, 400)
        self.login("Kp Kdt")
        people = {person["id"]: person for person in self.client.get("/api/people/").json()}
        self.assertEqual(people[str(self.own.id)]["assignment"], "Patr 12")
        self.assertEqual(people[str(self.own.id)]["location"], "Urlaub")

    def test_foreign_update_delete_and_unit_spoofing(self):
        self.login()
        for payload in ({"changes": [self.change(self.other)]},
                        {"deletes": [{"id": str(self.other.id), "version": 1}]},
                        {"changes": [self.change(unit="Bivio")]},
                        {"changes": [{"id": str(uuid4()), "name": "Neu", "unit": "Bivio"}]}):
            self.assertEqual(self.post(payload).status_code, 403)
        self.other.refresh_from_db()
        self.assertEqual(self.other.version, 1)

    def test_conflict_rolls_back_entire_batch(self):
        self.login()
        self.assertEqual(self.post({"changes": [self.change(name="Aktuell")]}).status_code, 200)
        identifier = str(uuid4())
        response = self.post({"changes": [{"id": identifier, "name": "Neu"}, self.change(name="Veraltet")]})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(Person.objects.filter(pk=identifier).exists())
        self.own.refresh_from_db()
        self.assertEqual(self.own.name, "Aktuell")
        self.assertEqual(self.post({"deletes": [{"id": str(self.own.id), "version": 1}]}).status_code, 409)

    def test_removed_person_cannot_be_recreated_by_stale_update(self):
        self.login()
        change = self.change()
        self.own.delete()
        self.assertEqual(self.post({"changes": [change]}).status_code, 409)

    def test_unmentioned_people_are_preserved(self):
        self.login()
        untouched = Person.objects.create(unit="Ambos", name="Parallel erfasst")
        self.assertEqual(self.post({"changes": [self.change()]}).status_code, 200)
        self.assertTrue(Person.objects.filter(pk=untouched.pk, version=1).exists())

    def test_validation_and_atomic_import(self):
        self.login()
        for invalid in ([], {"changes": "bad"}, {"changes": [None]},
                        {"changes": [{"id": "bad", "name": "X"}]},
                        {"changes": [self.change(name=" ")]},
                        {"changes": [self.change(rank="X" * 41)]},
                        {"changes": [self.change(version=True)]},
                        {"changes": [self.change(comment=123)]},
                        {"changes": [self.change(), self.change()]},
                        {"deletes": [None]},
                        {"changes": [{"id": str(uuid4()), "name": "X"}] * 501}):
            with self.subTest(payload=str(invalid)[:100]):
                self.assertEqual(self.post(invalid).status_code, 400)
        response = self.post({"changes": [self.change(name="Valid"), {"id": str(uuid4()), "name": ""}]})
        self.assertEqual(response.status_code, 400)
        self.own.refresh_from_db()
        self.assertEqual(self.own.name, "Eigene Person")

    def test_malformed_and_oversized_requests(self):
        self.login()
        for raw in ("{", b"\xff"):
            self.assertEqual(self.client.post("/api/people/", raw, content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post("/api/people/", " " * 1_000_001, content_type="application/json").status_code, 413)
        self.assertEqual(self.client.put("/api/people/", "{}", content_type="application/json").status_code, 405)

    def test_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users["Ambos"])
        body = json.dumps({"changes": [self.change()]})
        self.assertEqual(client.post("/api/people/", body, content_type="application/json").status_code, 403)
        client.get("/api/session/")
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/api/people/", body, content_type="application/json",
                                     HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_session_home_and_ambiguous_role(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.login("Kdo Z")
        self.assertEqual(self.client.get("/api/session/").json(), {"role": "zug", "unit": "Kdo Z"})
        self.assertContains(self.client.get("/"), '<html data-server lang=')
        self.users["Kdo Z"].groups.add(Group.objects.get(name="Ambos"))
        self.assertEqual(self.client.get("/api/people/").status_code, 403)

    def test_map_permissions_and_import_after_refactor(self):
        self.login()
        feature = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [8, 47]}, "properties": {}}
        record = {"title": "Test", "kind": "room", "layer": "myRED:Ambos", "feature": feature}
        response = self.client.post("/api/map/", json.dumps(record), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        identifier = response.json()[0]["id"]
        self.login("Bivio")
        self.assertEqual(self.client.get("/api/map/").json()[0]["id"], identifier)
        self.assertEqual(self.client.post("/api/map/", json.dumps(record), content_type="application/json").status_code, 403)
        self.login("Kp Kdt")
        self.assertEqual(self.client.get("/api/map/").json()[0]["id"], identifier)
        record["layer"] = "General"
        self.assertEqual(self.client.post("/api/map/", json.dumps(record), content_type="application/json").status_code, 200)
        response = self.client.post("/api/map/", json.dumps({"importName": "KADAS", "records": [record]}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        imported = Karteneintrag.objects.get(layer="kadas:General")
        self.assertEqual(imported.feature["properties"]["importedLayer"]["name"], "KADAS")
        self.assertEqual(self.client.delete("/api/map/", json.dumps({"id": str(imported.id)}), content_type="application/json").status_code, 403)
