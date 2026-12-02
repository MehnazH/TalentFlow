
from app import create_app, db
from app.models import (
    User, Candidate, Interview,
    OfferLetter, Onboarding, Document
)
from sqlalchemy import text

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.session.execute(text("SELECT 1"))
        print("MySQL connected successfully!")

        db.create_all()
        print("All database tables created successfully!")

    app.run(debug=True)
