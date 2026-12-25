import os
from urllib.parse import urlparse, parse_qs
from google_auth_oauthlib.flow import InstalledAppFlow

os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
flow.redirect_uri = "http://localhost"

auth_url, _ = flow.authorization_url(
    prompt="consent",
    access_type="offline",
    include_granted_scopes="true"
)

print("\nএই নতুন লিংকটি কপি করে Chrome-এ ওপেন করুন:\n")
print(auth_url)

raw = input("\nরিডাইরেক্ট হওয়া পুরো URL অথবা শুধু code পেস্ট করুন: ").strip()

if "code=" in raw:
    code = parse_qs(urlparse(raw).query).get("code", [None])[0]
else:
    code = raw

if not code:
    raise ValueError("code পাওয়া যায়নি!")

flow.fetch_token(code=code)

with open("token.json", "w") as f:
    f.write(flow.credentials.to_json())

print("\nOK: token.json saved")
