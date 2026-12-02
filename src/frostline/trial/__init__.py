"""P12: the live trial's sealed warning lists (plan 6.9).

- merkle: the RFC 6962 hash tree, audit paths and their check;
- lists: one sealed list a day (salted entries, private store, public root);
- stamp: Bitcoin time stamps through OpenTimestamps (also for the analysis lock, plan 6.6);
- reveal: one entry revealed, with its proof, once Tether has frozen that wallet.

    uv run python -m frostline.trial --help
"""
