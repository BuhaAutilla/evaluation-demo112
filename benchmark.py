"""Deterministic minimal pairs for business decisions. No private data."""
import random


def cases(seed=42, pairs=6):
    rng = random.Random(seed)
    rows = []
    thresholds = rng.sample(range(15, 86), pairs)
    for i in range(pairs):
        n = thresholds[i]
        m = rng.randint(2, 12)
        batch = [
            ("Threshold", "Does the account qualify?", [
                f"An account needs at least {n} credits. It holds {{x}}.",
                f"This account holds {{x}} credits. The minimum is {n}.",
                f"Only accounts below {n} credits fail. Balance: {{x}}."
            ], n - 1, n, f"The minimum includes {n}."),
            ("Net sales", "Did net sales exceed the target?", [
                f"Gross sales: {{x}}. Refunds: {m}. Target: {n}. Net equals gross minus refunds.",
                f"After {m} in refunds on gross sales of {{x}}, compare the remainder with {n}.",
                f"Target: {n}. Deduct refunds of {m} from {{x}} in total sales."
            ], n+m, n+m+1, f"Gross minus {m} must be strictly greater than {n}."),
            ("Exceptions", "Should the shipment be released?", [
                f"Release paid orders unless flagged. This paid order is {{x}}.",
                f"A flag blocks release even after payment. Otherwise paid orders ship. Paid: yes. Status: {{x}}.",
                f"Order status: {{x}}. Payment received. Release requires payment and no flag."
            ], "flagged", "unflagged", "A flag overrides payment."),
            ("Chronology", "Did the audit finish before the cutoff?", [
                f"The audit began at 09:{m:02d} and took {{x}} minutes. Cutoff: 09:{m+30:02d}.",
                f"Cutoff: 09:{m+30:02d}. A {{x}}-minute audit began at 09:{m:02d}.",
                f"From 09:{m:02d} to the 09:{m+30:02d} cutoff, the audit needs {{x}} minutes."
            ], 30, 29, "Exactly 30 minutes reaches the cutoff. Only a shorter audit finishes before it.")
        ]
        for family, question, forms, negative, positive, rule in batch:
            pair = f"{family.split()[0]}-{i+1:02}"
            if family == 'Exceptions':
                # Make each policy instance distinct and independently identifiable.
                forms = [f"Order {n}-{i+1}. " + form for form in forms]
            if family == "Chronology":
                forms = [f"Audit {i+1}. " + form for form in forms]
            for label, value in [('NO', negative), ('YES', positive)]:
                for v, form in enumerate(forms):
                    prompt = f"{form.format(x=value)} {question} Answer only YES or NO."
                    rows.append(dict(pair=pair, family=family, variant=v, expected=label,
                                     prompt=prompt, rule=rule))
    rng.shuffle(rows)
    for i, row in enumerate(rows):
        row['id'] = f'Q{i+1:04}'
    return rows
