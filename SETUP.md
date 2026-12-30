# Setting it up after you clone it

Two files are deliberately missing from this repository. They are the private
half of the software, and without them nothing you build can be sold.

## 1. The licence secret

```
cp backend/license_secret.example.py backend/license_secret.py
```

Open it and put a long random value in `SECRET`. Make one with:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

This value is what proves a licence key came from you. Keep a backup. If you
change it after keys have been issued, every key already with a customer stops
working.

Without this file the software still runs, as an unlicensed development build.

## 2. The signing key, if you build the Android app

```
cd android
cp gradle.properties.example gradle.properties
cp local.properties.example local.properties
keytool -genkeypair -v -keystore keystore/grocerypos.keystore \
  -alias grocerypos -keyalg RSA -keysize 4096 -validity 10950
```

Put the password you chose into `gradle.properties`, and point
`local.properties` at your own Android SDK.

Keep `android/keystore/` and `android/gradle.properties` safe. They are your
signature as the app's publisher: lose them and no future version of the app
can replace one already installed on a customer's phone.

## 3. Run it

```
python run.py
```

Then open <http://127.0.0.1:8000/> and sign in as `admin` / `admin123`.

Nothing to install first. The software uses only what comes with Python 3.
