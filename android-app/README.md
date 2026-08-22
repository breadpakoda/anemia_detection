# ClearSight Android app

This is a separate offline Android app. It uses the float16 TensorFlow Lite model in `app/src/main/assets`, takes a picture or selects a photo, extracts the lower-eye pink/red region, and classifies it with the same rule as the web app:

- probability `< 0.65`: anemia signal / blood-test discussion
- probability `>= 0.65`: no strong anemia signal

## Build the APK

Open the `android-app` folder in Android Studio, allow Gradle to sync, connect the Samsung M14 or select an emulator, then choose **Build > Build APK(s)**. The APK will be under:

```text
app/build/outputs/apk/debug/app-debug.apk
```

The phone must run Android 8.0 (API 26) or later. The app does not need internet access after installation.
