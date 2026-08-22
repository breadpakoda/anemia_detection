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

The app offers separate camera and manual-upload paths. Both use the same OpenCV eye-presence guard, then extract the strongest pink/red lower-eyelid region before prediction. The model resizes that extracted RGB crop to `224x224x3` float32 and emits a sigmoid probability. The current screening rule classifies probabilities below `0.65` as anemia and recommends discussing a blood test; values at or above `0.65` are not classified as anemia. Camera results are labeled as camera results and are not artificially forced toward a non-anemia outcome. The eye detector and color extractor must be tested across phone cameras, lighting, skin tones, and eye positions. Thresholds are screening defaults and must be validated against the training labels and a clinically representative test set before real-world deployment. This is not a diagnosis or a substitute for a blood test.
