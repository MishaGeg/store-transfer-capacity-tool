
BRAND_SEGMENTS = (
    ("AWLAB", "ADULTS"),
    ("AWLAB", "KIDS"),
    ("BAMB", "KIDS"),
    ("BATA", "ADULTS"),
    ("CORSO", "ADULTS"),
    ("CORSO", "KIDS"),
    ("ECCO", "ADULTS"),
    ("ECCO", "KIDS"),
    ("ECOMM", "ADULTS"),
    ("GEOX", "ADULTS"),
    ("GEOX", "KIDS"),
    ("REPLAY", "ADULTS"),
    ("SCARPIERA", "ADULTS"),
    ("STUDIO", "ADULTS"),
)

AGE_GROUPS = ("ADULTS", "KIDS")

BRAND_SCOPES = {
    "AWLAB": (("AWLAB", "ADULTS"), ("AWLAB", "KIDS"), ("ECOMM", "ADULTS")),
    "BAMBINO": (("BAMB", "KIDS"), ("ECCO", "KIDS"), ("GEOX", "KIDS")),
    "BATA": (("BATA", "ADULTS"),),
    "CORSO": (("CORSO", "ADULTS"), ("CORSO", "KIDS")),
    "SCARPIERA": (("SCARPIERA", "ADULTS"),),
    "STUDIO": (("STUDIO", "ADULTS"),),
}

def is_valid_pair(brand, age_group):
    return (brand, age_group) in BRAND_SEGMENTS

def get_brands_by_age_group(age_group):
    result = []
    for brand, rule_age_group in BRAND_SEGMENTS:
        if rule_age_group == age_group:
            result.append(brand)
    return sorted(result)
