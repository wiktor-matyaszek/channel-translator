# Security

Channel Translator runs on your own computer and talks only to Google. Everything that gives access to a channel stays in the user's `data` folder: `client_secret.json`, `token.json` (manages the channel) and the Gemini key. There is no server and no shared account.

## Reporting a problem

If you find a way the tool could leak keys or tokens, give someone else access to a channel, or change a channel without the user asking:

1. **Do not open a public issue with details.**
2. Report it privately: **Security** tab of this repository → **Report a vulnerability**.
3. If that button is not available, open an issue titled "Security contact" **without any details**, and we will reach out.

## If your own keys leaked

See "Your keys stay with you" in the [README](README.md#your-keys-stay-with-you) / [README.pl.md](README.pl.md#twoje-klucze-zostają-u-ciebie): what each file grants and how to revoke it.

---

**Po polsku:** problem z bezpieczeństwem zgłoś prywatnie (karta **Security** → **Report a vulnerability**), nigdy w publicznym zgłoszeniu ze szczegółami. Jeśli wyciekły Twoje klucze, w README jest opis, co każdy plik daje i jak go unieważnić.
