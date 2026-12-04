r"""Run only the design preview, without loading .env, databases or app workers.

    .\venv\Scripts\python.exe scripts/run_ui_preview.py
    Open http://127.0.0.1:5083/preview/ui/
"""
import argparse
import importlib.util
from pathlib import Path

from flask import Flask, redirect, url_for


def create_preview_app():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('binspa_ui_preview', root / 'app/routes/ui_preview_bp.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    app = Flask('binspa_design_preview', template_folder=str(root / 'app/templates'),
                static_folder=str(root / 'app/static'), static_url_path='/static')
    app.register_blueprint(module.ui_preview_bp)
    staff_spec = importlib.util.spec_from_file_location('binspa_staff_ui_preview', root / 'app/routes/ui_staff_preview_bp.py')
    staff_module = importlib.util.module_from_spec(staff_spec)
    staff_spec.loader.exec_module(staff_module)
    app.register_blueprint(staff_module.ui_staff_preview_bp)

    @app.get('/')
    def index():
        return redirect(url_for('ui_preview.home'))

    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=5083)
    args = parser.parse_args()
    create_preview_app().run(host='127.0.0.1', port=args.port, debug=False, load_dotenv=False)
