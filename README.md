# Laptop Handover Report

Turn observed equipment counts, inspection results, and condition notes into a reproducible handover checklist. This is an IT asset handoff tool, not an onboarding checklist or a signed receipt. Python 3.10+, standard library only.

```text
python handover.py inspection.json
python handover.py inspection.json --format json
```

The fixture reports a hold because the charger is missing and disk encryption hasn't been confirmed. Cosmetic findings and optional check failures are warnings. Missing expected equipment, required failed or unperformed checks, blocking findings, and damaged or unknown condition require follow-up. Exit **0** means ready for review, **1** means hold, and **2** means an input error. The tool makes no changes to the device or to custody records. Use non-sensitive asset IDs and don't include credentials or personal client information in notes.

## Exercise

Copy the fixture. Set the charger count to one and the required disk encryption check to passed after a simulated inspection. The report becomes ready for review. Add a blocking finding about a damaged battery to see it return to hold.

```text
python -m unittest discover -v
```
