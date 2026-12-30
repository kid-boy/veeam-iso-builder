# Security

Do not open a public issue containing a vulnerability exploit, secrets, customer data, or real generated answer files. Contact the repository owner privately through an available GitHub private channel for sensitive disclosures. Do not publish proof-of-concept credentials.

Generated media contain password hashes or may contain user-supplied cleartext Windows answers. Restrict read access, keep media off shared storage, unmount and securely dispose of it after deployment. The local web server listens on loopback only and requires an access token that changes on every start, because other local accounts can also reach loopback. Do not share the printed address. Traffic is unencrypted HTTP; use SSH port forwarding for remote access. Answer files with a DOCTYPE or larger than 4 MiB are rejected. The program never needs root to build media. Review vendor licensing and validate in disposable lab systems.
