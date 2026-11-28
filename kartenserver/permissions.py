"""Shared account and unit permissions for all application APIs."""
UNITS = ("Kdo Z", "Ambos", "Bivio", "Canale")
COMMAND_ROLE = "Kp Kdt"


def account(user):
    if not user.is_authenticated:
        return None
    groups = set(user.groups.values_list("name", flat=True))
    if COMMAND_ROLE in groups:
        return {"role": "kp", "unit": None}
    assigned = groups.intersection(UNITS)
    if len(assigned) == 1:
        return {"role": "zug", "unit": assigned.pop()}
    if user.is_staff:
        return {"role": "admin", "unit": None}
    return None


def readable_units(role):
    if role and role["role"] == "kp":
        return UNITS
    if role and role["role"] == "zug":
        return (role["unit"],)
    return ()


def writable_units(role):
    return (role["unit"],) if role and role["role"] == "zug" else ()


def map_access(role):
    units = readable_units(role)
    if not units:
        return (), ()
    writable = ("General",) if role["role"] == "kp" else unit_layers(role["unit"])
    readable = ("General", *(layer for unit in UNITS for layer in unit_layers(unit)))
    imports = ("kadas:General", *(f"kadas:{unit}" for unit in units))
    names = ("GRID", "Referenz", "BLEM", *imports,
             *(name for layer in readable for name in layer_names(layer)))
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
