# O01 4C.2A · iOS simulator launch

Use a fresh folder and an empty dedicated GitHub repository with Actions enabled. Prefer private access because the embedded original Debug app includes compiled project assets. No signing secrets, third-party dependencies, Flutter checkout, device or local Mac are required. Use Git for Windows and Python 3.11+.

From the extracted root in PowerShell run the checks. Continue after OK.

    python -B .\check.py

Create a new commit. Keep simulator-app.zip intact as a regular Git blob. A GitHub browser upload is unsuitable for the large ZIP. Keep .github/workflows/ios42.yml and .gitattributes.

    git init -b main
    git config core.autocrlf false
    git add -f -- .
    git commit -m "O01 4C2A archived simulator launch"
    git remote add origin https://github.com/OWNER/REPO.git
    git push -u origin main

Substitute your empty repository URL. Never force-push over previous work. Select Actions → O01 4C2A iOS simulator launch → Run workflow → main. Return the entire evidence-4C2A-simulator.zip downloaded from Artifacts even for a failed job. If GitHub cannot create an artifact, return the job log and failing step. Keep logs and screenshots private.

The job checks a pinned simulator archive, records tool versions, chooses an available iOS 27 iPhone type, creates its own simulator, installs the unchanged app and samples launch. The workflow does not run probes or rebuild the app. The two strict signing checks are recorded separately and remain subject to review even on green CI. A green job only requests review. Missing simulator or installation failure leaves this stage open. No re-signing or replacement permitted by this workflow. GitHub may charge for hosted minutes depending on the account.
