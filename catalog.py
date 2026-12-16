TRANSFER_GROUPS = {
    "BATABAMBINO": (("BATA", "ADULTS"), ("BAMB", "KIDS")),
    "ECCO KIDS": (("ECCO", "KIDS"),),
    "GEOX KIDS": (("GEOX", "KIDS"),),
    "CORSO": (("CORSO", "ADULTS"), ("CORSO", "KIDS")),
    "ECCO ADULTS": (("ECCO", "ADULTS"),),
    "GEOX ADULTS": (("GEOX", "ADULTS"),),
    "SCARPIERA": (("SCARPIERA", "ADULTS"),),
    "STUDIO": (("STUDIO", "ADULTS"),),
}

CAPACITY_GROUPS = {
    "BATABAMBINO": ("BATABAMBINO", "ECCO KIDS", "GEOX KIDS"),
    "CORSO": ("CORSO",),
    "ECCO ADULTS": ("ECCO ADULTS",),
    "GEOX ADULTS": ("GEOX ADULTS",),
    "SCARPIERA": ("SCARPIERA",),
    "STUDIO": ("STUDIO",),
}

TOTAL_ONLY_GROUPS = ("CORSO",)

HIDDEN_LOCATION_CODES = {"AW1-0105", "AW1-0186", "RE1-0101", "RE1-0186"}

BRAND_SCOPES = {
    "BAMBINO": ("BATABAMBINO",),
    "BATA": ("BATABAMBINO",),
    "CORSO": ("CORSO",),
    "SCARPIERA": ("SCARPIERA",),
    "STUDIO": ("STUDIO",),
}


def capacity_group_of(transfer_group):
    for capacity_group, transfer_groups in CAPACITY_GROUPS.items():
        if transfer_group in transfer_groups:
            return capacity_group
    return None


def capacity_group_pairs(capacity_group):
    pairs = []
    for transfer_group in CAPACITY_GROUPS[capacity_group]:
        pairs.extend(TRANSFER_GROUPS[transfer_group])
    return pairs
