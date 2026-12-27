# Publish FieldLedger to GitHub

1. Download and unzip `fieldledger-github-ready.zip`.
2. Open Terminal and `cd` into the extracted `fieldledger` folder.
3. Create a **public** repository on GitHub named `fieldledger-construction-intelligence`. Do not initialize it with a README, license or `.gitignore` because those files are already in this project.
4. Run the following commands, replacing `YOUR_GITHUB_USERNAME` with your username:

```bash
git init
git add .
git commit -m "Build FieldLedger construction operations intelligence demo"
git branch -M main
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/fieldledger-construction-intelligence.git
git push -u origin main
```

5. Open the repository page and confirm the README renders. Use the repository URL for the application portfolio question.

Before pushing, make sure you have not created a `.env` file with secrets. `.env` and the local `.data/` database are excluded by `.gitignore`.
