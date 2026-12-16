
BRAND_SEGMENTS = (
    ("BAMB", "KIDS"),
    ("BATA", "ADULTS"),
    ("CORSO", "ADULTS"),
    ("CORSO", "KIDS"),
    ("ECCO", "ADULTS"),
    ("ECCO", "KIDS"),
    ("GEOX", "ADULTS"),
    ("GEOX", "KIDS"),
    ("SCARPIERA", "ADULTS"),
    ("STUDIO", "ADULTS"),
)

AGE_GROUPS = ("ADULTS", "KIDS")

HIDDEN_LOCATION_CODES = {"AW1-0105", "AW1-0186", "RE1-0101", "RE1-0186"}

BRAND_SCOPES = {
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
