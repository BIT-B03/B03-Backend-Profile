import os
from datetime import datetime, timedelta
from typing import Optional

from flask import current_app

from app.extensions import db
from app.models.pelamar_model import Pelamar


def cleanup_confirmed_applicants(days_to_keep: int = 7, app: Optional[object] = None) -> dict:
    """
    Delete applicants (Pelamar) that have been confirmed by admin (status 'accepted' or 'rejected')
    and are older than a retention window, along with their stored CV files, to prevent DB bloat.

    Parameters:
        days_to_keep (int): Number of days to retain confirmed applicants before deletion.
        app (Flask): Optional Flask app instance to ensure an application context when run via scheduler.

    Returns:
        dict: Summary of deletion with counts and any errors.
    """
    summary = {"deleted_rows": 0, "deleted_files": 0, "errors": []}

    def _run():
        try:
            # Log/print di awal run untuk verifikasi scheduler memicu fungsi
            try:
                current_app.logger.info(f"cleanup_confirmed_applicants: start run at {datetime.utcnow().isoformat()}")
            except Exception:
                print(f"[cleanup] start run at {datetime.utcnow().isoformat()}")
            cutoff = datetime.utcnow() - timedelta(days=days_to_keep)
            # Select confirmed (non-pending) pelamar older than cutoff
            to_delete = (
                db.session.query(Pelamar)
                .filter(Pelamar.status.in_(["accepted", "rejected"]))
                .filter(Pelamar.created_at < cutoff)
                .all()
            )

            for pelamar in to_delete:
                if pelamar.cv_file:
                    try:
                        base_path = None
                        try:
                            base_path = os.path.join(current_app.root_path, "static")
                        except Exception:
                            base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static"))

                        cv_path = pelamar.cv_file
                        filename = os.path.basename(pelamar.cv_file)
                        uploads_dir = os.path.join(base_path, "uploads", "cv")

                        abs_uploads_dir = os.path.realpath(uploads_dir)
                        abs_cv_path = os.path.realpath(os.path.join(abs_uploads_dir, filename))

                        try:
                            common = os.path.commonpath([abs_cv_path, abs_uploads_dir])
                        except Exception:
                            common = None

                        if common != abs_uploads_dir:
                            raise ValueError(f"CV path outside uploads dir: {pelamar.cv_file}")

                        _, ext = os.path.splitext(filename)
                        allowed_exts = {'.pdf', '.doc', '.docx', '.txt'}
                        if ext.lower() not in allowed_exts:
                            summary["errors"].append(f"Skipping file with disallowed extension (id={pelamar.id}): {filename}")
                        else:
                            if os.path.exists(abs_cv_path):
                                os.remove(abs_cv_path)
                                summary["deleted_files"] += 1
                    except Exception as e:
                        summary["errors"].append(f"File delete error (id={pelamar.id}): {e}")

                try:
                    db.session.delete(pelamar)
                    summary["deleted_rows"] += 1
                except Exception as e:
                    summary["errors"].append(f"Row delete error (id={pelamar.id}): {e}")

            try:
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                summary["errors"].append(f"Commit error: {e}")

        except Exception as e:
            summary["errors"].append(f"Cleanup run error: {e}")

        # Log/print ringkasan setelah run
        try:
            current_app.logger.info(f"cleanup_confirmed_applicants: finished run, summary={summary}")
        except Exception:
            print(f"[cleanup] finished run at {datetime.utcnow().isoformat()}, summary={summary}")

    # Ensure we have an app context for DB/Flask pathing when called via APScheduler
    if app is not None:
        with app.app_context():
            _run()
    else:
        # Try using an existing context; if none, just run (DB may still work if configured globally)
        _run()

    return summary
