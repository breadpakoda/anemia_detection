# ClearSight

Phone-friendly PWA for an eye-photo anemia pre-screen using `best_resnet50_finetuned.keras`.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000`. To test from a phone on the same Wi-Fi, run `ipconfig`, then open `http://YOUR-PC-IP:5000` on the phone. Allow the firewall prompt for Python if Windows asks.

## MySQL login setup

The app uses MySQL database `anemia` and creates the `users` table automatically. Start MySQL, then configure these environment variables before running the app:

```powershell
$env:MYSQL_HOST = "localhost"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = "12345"
$env:MYSQL_DATABASE = "anemia"
$env:FLASK_SECRET_KEY = "replace-with-a-long-random-value"
python app.py
```

Users enter their own user ID. The requested password is `12345`; passwords are stored as hashes, never as plain text. Each first login creates a user row in `anemia.users`.

## Vercel deployment

The repository includes `vercel.json`, `api/index.py`, and `.vercelignore` for a Flask deployment. From the project directory, install the Vercel CLI, log in, and deploy:

```powershell
npm install -g vercel
vercel
vercel --prod
```

The Vercel function loads `best_resnet50_finetuned.keras` and uses the same eye detection, conjunctiva ROI extraction, and `0.65` threshold as the local app. The Keras model is about 214 MB before Python dependencies are bundled, so Vercel may reject this single-function deployment because of serverless function size or TensorFlow runtime limits. If that happens, keep the frontend on Vercel and move `/api/analyze` plus the model to a container service such as Azure Container Apps, Cloud Run, or an inference endpoint.

The app offers separate camera and manual-upload paths. Both use the same OpenCV eye-presence guard, then extract the strongest pink/red lower-eyelid region before prediction. The model resizes that extracted RGB crop to `224x224x3` float32 and emits a sigmoid probability. The current screening rule classifies probabilities below `0.65` as anemia and recommends discussing a blood test; values at or above `0.65` are not classified as anemia. Camera results are labeled as camera results and are not artificially forced toward a non-anemia outcome. The eye detector and color extractor must be tested across phone cameras, lighting, skin tones, and eye positions. Thresholds are screening defaults and must be validated against the training labels and a clinically representative test set before real-world deployment. This is not a diagnosis or a substitute for a blood test.
