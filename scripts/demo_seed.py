import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.demo_seed import reset_demo_data, seed_demo_data  # noqa: E402


def main() -> None:
    action = sys.argv[1] if len(sys.argv) > 1 else "seed"
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if action == "reset":
            print(reset_demo_data(db))
        elif action == "reseed":
            reset_demo_data(db)
            print(seed_demo_data(db))
        else:
            print(seed_demo_data(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()
