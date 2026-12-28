from flask import Flask

import settings
from core import apis, auth, pages

app = Flask(__name__, static_folder=None, template_folder="web/templates")
app.secret_key = settings.secret_key
# a whole wiki page can be pasted
app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Lax", MAX_FORM_MEMORY_SIZE=4 * 1024 * 1024)
app.register_blueprint(auth.bp)
app.register_blueprint(pages.bp)
app.register_blueprint(apis.bp)

if __name__ == "__main__":
    app.run()
