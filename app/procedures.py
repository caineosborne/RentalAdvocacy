"""Keep the rule and its practical procedure together for common renter questions."""

import re


ACT = "act-2008-073:sec."
BOND_PAYMENT = ("125", "136", "136A", "136AA", "136B", "136D", "136E", "402")
EMERGENCY_REPAIRS = ("214", "216", "217", "218", "219", "220")


def procedure_candidates(question, units):
    text = question.casefold()
    rooming = bool(re.search(r"\brooming accommodation\b", text))
    residential = bool(re.search(r"\b(?:general residential tenancy|moveable dwelling tenancy)\b", text))
    procedures = {}
    bond_payout = (
        re.search(r"\bbond\b", text)
        and re.search(r"\b(?:deduct\w*|keep\w*|kept|withhold\w*|claim\w*|refund\w*|return\w*|disput\w*|bond back|back my bond|charged?|charges|part of|tak(?:e|ing)|took)\b", text)
    ) or (
        re.search(r"\bnotice of (?:claim|application for payment)\b", text)
        and re.search(r"\b(?:rta|residential tenancies authority)\b", text)
    )
    if bond_payout:
        conditions = ("253",) if rooming and not residential else ("188", "253") if rooming else ("188",)
        multiple_contributors = re.search(r"\b(?:co.tenants?|housemates?|multiple contributors)\b", text)
        applicant = ("130", "133", "134", "135") if multiple_contributors else ("126", "128", "129")
        for section in (*conditions, *applicant, *BOND_PAYMENT):
            procedures[ACT + section] = "Bond deductions and payment procedure"

    emergency = re.search(
        r"\b(?:emergency repair\w*|burst (?:water )?(?:pipe|service)|serious (?:water|roof) leak|"
        r"blocked (?:toilet|lavatory)|no hot water|"
        r"hot water(?: (?:system|supply|heater))? (?:has |is )?(?:broken|stopped working|failed|not working))\b",
        text,
    ) or (
        re.search(r"\b(?:hot water|hot-water)\b", text)
        and re.search(r"\b(?:broken|breakdown|stopped working|not working|emergency|repair)\b", text)
    )
    if emergency and (not rooming or residential):
        for section in EMERGENCY_REPAIRS:
            procedures[ACT + section] = "Emergency repair contact, authorisation and payment procedure"
    return {key: title for key, title in procedures.items() if key in units}
