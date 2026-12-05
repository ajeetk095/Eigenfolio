### Contact form email
The About page contact form sends mail through Gmail SMTP over SSL. Configure
Streamlit Community Cloud secrets (App settings → Secrets) using the example in
`.streamlit/secrets.example.toml`; use a Google **App Password**, never your
regular Gmail password. The form validates inputs, keeps them available if
sending fails, and clears them after a successful send. SMTP errors and secrets
are not shown to visitors. You may instead set `GMAIL_EMAIL` and
`GMAIL_APP_PASSWORD` environment variables for local deployment. Never commit
real credentials or a populated `secrets.toml`.

