# Profiles (example)

Each real person lives in **`profiles/<id>/`** on your machine (gitignored).

```
profiles/jane-doe/
  profile.json       # {"id": "jane-doe", "name": "Jane Doe"}
  master_cv.md       # facts the model may use
  cv_guidelines.md   # tone and structure for this person
  sources/           # optional raw resumes
```

Create one:

```bash
python cli.py create-profile --name "Jane Doe"
# optional: --cv path/to/cv.md
```

Then tailor:

```bash
python cli.py --profile jane-doe --urls "https://example.com/job"
```

In Discord: `/cvforge` and pick **profile**.

Drafts are saved under `outputs/<profile-id>/<company-role>/`.
