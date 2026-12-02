
import os
from uuid import uuid4
from flask import (
    Blueprint, render_template, redirect,
    url_for, request, flash, current_app,
    send_from_directory, abort
)
from flask_login import login_required
from sqlalchemy import or_
from werkzeug.utils import secure_filename
from app import db
from app.models import Candidate, Interview, OfferLetter, Onboarding

main = Blueprint("main", __name__)

STATUSES = [
    "Applied", "Screening", "Shortlisted",
    "Interview", "Offered", "Hired", "Rejected"
]


def resume_folder():
    folder = os.path.join(
        current_app.root_path, "..", "uploads", "resumes"
    )
    os.makedirs(folder, exist_ok=True)
    return folder


def save_resume(file):
    if not file or not file.filename:
        return None

    filename = secure_filename(file.filename)

    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF resumes are allowed.")

    filename = uuid4().hex + "_" + filename
    file.save(os.path.join(resume_folder(), filename))
    return filename


@main.route("/")
def home():
    return redirect(url_for("auth.login"))


@main.route("/dashboard")
@login_required
def dashboard():
    return render_template(
        "dashboard.html",
        candidates=Candidate.query.count(),
        interviews=Interview.query.count(),
        offers=OfferLetter.query.count(),
        onboarding=Onboarding.query.count()
    )


@main.route("/candidates")
@login_required
def candidates():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "")

    query = Candidate.query

    if search:
        query = query.filter(
            or_(
                Candidate.name.ilike(f"%{search}%"),
                Candidate.email.ilike(f"%{search}%"),
                Candidate.position.ilike(f"%{search}%")
            )
        )

    if status in STATUSES:
        query = query.filter_by(status=status)

    records = query.order_by(Candidate.id.desc()).all()

    return render_template(
        "candidates.html",
        candidates=records,
        search=search,
        status=status,
        statuses=STATUSES
    )


@main.route("/candidates/add", methods=["GET", "POST"])
@login_required
def add_candidate():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        position = request.form.get("position", "").strip()

        if not name or not email or not position:
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("main.add_candidate"))

        try:
            resume = save_resume(request.files.get("resume"))
        except ValueError as error:
            flash(str(error), "danger")
            return redirect(url_for("main.add_candidate"))

        candidate = Candidate(
            name=name,
            email=email,
            phone=request.form.get("phone"),
            position=position,
            experience=request.form.get("experience"),
            resume=resume,
            status="Applied"
        )

        db.session.add(candidate)
        db.session.commit()

        flash("Candidate added successfully!", "success")
        return redirect(url_for("main.candidates"))

    return render_template(
        "candidate_form.html",
        candidate=None,
        statuses=STATUSES
    )


@main.route("/candidates/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_candidate(id):
    candidate = db.get_or_404(Candidate, id)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        position = request.form.get("position", "").strip()
        status = request.form.get("status")

        if not name or not email or not position or status not in STATUSES:
            flash("Please enter valid candidate details.", "danger")
            return redirect(url_for("main.edit_candidate", id=id))

        try:
            resume = save_resume(request.files.get("resume"))
        except ValueError as error:
            flash(str(error), "danger")
            return redirect(url_for("main.edit_candidate", id=id))

        candidate.name = name
        candidate.email = email
        candidate.phone = request.form.get("phone")
        candidate.position = position
        candidate.experience = request.form.get("experience")
        candidate.status = status

        old_resume = candidate.resume

        if resume:
            candidate.resume = resume

        db.session.commit()

        if resume and old_resume:
            old_path = os.path.join(resume_folder(), old_resume)
            if os.path.isfile(old_path):
                os.remove(old_path)

        flash("Candidate updated successfully!", "success")
        return redirect(url_for("main.candidates"))

    return render_template(
        "candidate_form.html",
        candidate=candidate,
        statuses=STATUSES
    )


@main.route("/candidates/status/<int:id>", methods=["POST"])
@login_required
def update_status(id):
    candidate = db.get_or_404(Candidate, id)
    status = request.form.get("status")

    if status in STATUSES:
        candidate.status = status
        db.session.commit()
        flash("Application status updated!", "success")

    return redirect(url_for("main.candidates"))


@main.route("/candidates/delete/<int:id>", methods=["POST"])
@login_required
def delete_candidate(id):
    candidate = db.get_or_404(Candidate, id)

    if (
        Interview.query.filter_by(candidate_id=id).first()
        or OfferLetter.query.filter_by(candidate_id=id).first()
        or Onboarding.query.filter_by(candidate_id=id).first()
    ):
        flash("Cannot delete a candidate with linked records.", "danger")
        return redirect(url_for("main.candidates"))

    resume = candidate.resume

    db.session.delete(candidate)
    db.session.commit()

    if resume:
        path = os.path.join(resume_folder(), resume)
        if os.path.isfile(path):
            os.remove(path)

    flash("Candidate deleted successfully!", "success")
    return redirect(url_for("main.candidates"))


@main.route("/candidates/resume/<int:id>")
@login_required
def download_resume(id):
    candidate = db.get_or_404(Candidate, id)

    if not candidate.resume:
        abort(404)

    return send_from_directory(
        resume_folder(),
        candidate.resume,
        as_attachment=True
    )


# Interview Scheduling Module

from datetime import datetime, date, time, timedelta

INTERVIEW_STATUSES = [
    "Scheduled", "Completed", "Cancelled", "Rescheduled"
]


def slot_available(interviewer, interview_date, interview_time,
                   candidate_id):

    start = datetime.combine(interview_date, interview_time)
    end = start + timedelta(minutes=30)

    records = Interview.query.filter(
        Interview.interview_date == interview_date,
        Interview.status.in_(["Scheduled", "Rescheduled"])
    ).all()

    for record in records:
        same_interviewer = (
            (record.interviewer or "").strip().lower()
            == interviewer.strip().lower()
        )

        same_candidate = record.candidate_id == candidate_id

        if same_interviewer or same_candidate:
            existing_start = datetime.combine(
                record.interview_date,
                record.interview_time
            )

            existing_end = existing_start + timedelta(minutes=30)

            if start < existing_end and end > existing_start:
                return False

    return True


def find_available_slot(interviewer, candidate_id, preferred_date):

    for day in range(30):

        current_date = preferred_date + timedelta(days=day)

        # Skip Saturdays and Sundays
        if current_date.weekday() >= 5:
            continue

        start = datetime.combine(current_date, time(9, 0))
        end = datetime.combine(current_date, time(17, 0))

        while start + timedelta(minutes=30) <= end:

            if start > datetime.now():

                if slot_available(
                    interviewer,
                    current_date,
                    start.time(),
                    candidate_id
                ):
                    return current_date, start.time()

            start += timedelta(minutes=30)

    return None, None


@main.route("/interviews")
@login_required
def interviews():

    records = db.session.query(
        Interview, Candidate
    ).join(
        Candidate,
        Interview.candidate_id == Candidate.id
    ).order_by(
        Interview.interview_date,
        Interview.interview_time
    ).all()

    return render_template(
        "interviews.html",
        interviews=records,
        statuses=INTERVIEW_STATUSES
    )


@main.route("/interviews/schedule", methods=["GET", "POST"])
@login_required
def schedule_interview():

    candidates = Candidate.query.filter(
        Candidate.status.in_(
            ["Applied", "Screening", "Shortlisted", "Interview"]
        )
    ).order_by(Candidate.name).all()

    if request.method == "POST":

        candidate_id = request.form.get("candidate_id", type=int)
        interviewer = request.form.get("interviewer", "").strip()
        meeting_link = request.form.get("meeting_link", "").strip()
        scheduling_mode = request.form.get("scheduling_mode")

        candidate = db.session.get(Candidate, candidate_id) if candidate_id else None

        if not candidate or not interviewer:
            flash("Select a candidate and enter an interviewer.", "danger")
            return redirect(url_for("main.schedule_interview"))

        if candidate.status not in [
            "Applied", "Screening", "Shortlisted", "Interview"
        ]:
            flash("Candidate is not eligible for scheduling.", "danger")
            return redirect(url_for("main.schedule_interview"))

        if meeting_link and not meeting_link.startswith(
            ("https://", "http://")
        ):
            flash("Enter a valid meeting URL.", "danger")
            return redirect(url_for("main.schedule_interview"))

        try:
            interview_date = date.fromisoformat(
                request.form.get("interview_date", "")
            )
        except ValueError:
            flash("Please select a valid date.", "danger")
            return redirect(url_for("main.schedule_interview"))

        if interview_date < date.today():
            flash("Interview date cannot be in the past.", "danger")
            return redirect(url_for("main.schedule_interview"))

        if scheduling_mode == "automatic":

            interview_date, interview_time = find_available_slot(
                interviewer,
                candidate_id,
                interview_date
            )

            if interview_date is None:
                flash("No available slots found in the next 30 days.", "danger")
                return redirect(url_for("main.schedule_interview"))

        else:

            try:
                interview_time = time.fromisoformat(
                    request.form.get("interview_time", "")
                )
            except ValueError:
                flash("Please select an interview time.", "danger")
                return redirect(url_for("main.schedule_interview"))

            if datetime.combine(
                interview_date, interview_time
            ) <= datetime.now():
                flash("Interview must be scheduled in the future.", "danger")
                return redirect(url_for("main.schedule_interview"))

            if not slot_available(
                interviewer,
                interview_date,
                interview_time,
                candidate_id
            ):
                flash("Scheduling conflict! Choose another slot.", "danger")
                return redirect(url_for("main.schedule_interview"))

        interview = Interview(
            candidate_id=candidate_id,
            interviewer=interviewer,
            interview_date=interview_date,
            interview_time=interview_time,
            meeting_link=meeting_link,
            status="Scheduled"
        )

        candidate.status = "Interview"

        db.session.add(interview)
        db.session.commit()

        flash(
            f"Interview scheduled for {interview_date} "
            f"at {interview_time.strftime('%I:%M %p')}!",
            "success"
        )

        return redirect(url_for("main.interviews"))

    return render_template(
        "interview_form.html",
        candidates=candidates,
        today=date.today().isoformat()
    )


@main.route("/interviews/status/<int:id>", methods=["POST"])
@login_required
def update_interview_status(id):

    interview = db.get_or_404(Interview, id)
    status = request.form.get("status")

    if status in ["Completed", "Cancelled"]:

        interview.status = status
        db.session.commit()

        flash("Interview status updated!", "success")

    return redirect(url_for("main.interviews"))


@main.route("/interviews/delete/<int:id>", methods=["POST"])
@login_required
def delete_interview(id):

    interview = db.get_or_404(Interview, id)

    db.session.delete(interview)
    db.session.commit()

    flash("Interview deleted successfully!", "success")

    return redirect(url_for("main.interviews"))


# Digital Offer Letter Module

from io import BytesIO
from decimal import Decimal, InvalidOperation
from flask import send_file
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas


@main.route("/offers")
@login_required
def offers():

    records = db.session.query(
        OfferLetter, Candidate
    ).join(
        Candidate,
        OfferLetter.candidate_id == Candidate.id
    ).order_by(
        OfferLetter.id.desc()
    ).all()

    return render_template(
        "offers.html",
        offers=records
    )


@main.route("/offers/create", methods=["GET", "POST"])
@login_required
def create_offer():

    candidates = Candidate.query.filter(
        Candidate.status.in_(["Shortlisted", "Interview"])
    ).order_by(Candidate.name).all()

    if request.method == "POST":

        candidate_id = request.form.get("candidate_id", type=int)
        designation = request.form.get("designation", "").strip()

        candidate = db.session.get(Candidate, candidate_id) if candidate_id else None

        if not candidate or not designation or len(designation) > 100:
            flash("Please enter valid employment details.", "danger")
            return redirect(url_for("main.create_offer"))

        if candidate.status not in ["Shortlisted", "Interview"]:
            flash("Candidate is not eligible for an offer.", "danger")
            return redirect(url_for("main.create_offer"))

        try:
            salary = Decimal(request.form.get("salary", ""))

            joining_date = date.fromisoformat(
                request.form.get("joining_date", "")
            )

            if not salary.is_finite() or salary <= 0 or salary > Decimal("9999999999.99"):
                raise ValueError

            if joining_date < date.today():
                raise ValueError

        except (ValueError, InvalidOperation):

            flash("Enter a valid salary and joining date.", "danger")
            return redirect(url_for("main.create_offer"))

        existing_offer = OfferLetter.query.filter(
            OfferLetter.candidate_id == candidate_id,
            OfferLetter.status.in_(["Pending", "Accepted"])
        ).first()

        if existing_offer:
            flash("An active offer already exists for this candidate.", "danger")
            return redirect(url_for("main.offers"))

        offer = OfferLetter(
            candidate_id=candidate_id,
            designation=designation,
            salary=salary,
            joining_date=joining_date,
            status="Pending"
        )

        candidate.status = "Offered"

        db.session.add(offer)
        db.session.commit()

        flash("Offer letter created successfully!", "success")

        return redirect(url_for("main.offers"))

    return render_template(
        "offer_form.html",
        candidates=candidates,
        today=date.today().isoformat()
    )


@main.route("/offers/download/<int:id>")
@login_required
def download_offer(id):

    offer = db.get_or_404(OfferLetter, id)
    candidate = db.get_or_404(Candidate, offer.candidate_id)

    buffer = BytesIO()

    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4

    pdf.setTitle(f"Employment Offer - {candidate.name}")

    # Header

    pdf.setFillColor(colors.HexColor("#151e30"))
    pdf.rect(0, height - 120, width, 120, fill=1, stroke=0)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 30)
    pdf.drawString(45, height - 55, "TalentFlow")

    pdf.setFont("Helvetica", 11)
    pdf.drawString(
        45, height - 80,
        "Human Resources | Hiring & Onboarding"
    )

    # Document title

    pdf.setFillColor(colors.HexColor("#7c3aed"))
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(45, height - 165, "EMPLOYMENT OFFER LETTER")

    pdf.setFillColor(colors.HexColor("#334155"))
    pdf.setFont("Helvetica", 10)

    pdf.drawString(
        45, height - 190,
        f"Reference: TF-OFFER-{offer.id:04d}"
    )

    pdf.drawString(
        45, height - 210,
        f"Offer Status: {offer.status}"
    )

    # Candidate details

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(45, height - 255, f"Dear {candidate.name},")

    pdf.setFont("Helvetica", 11)

    lines = [
        "We are pleased to extend an offer of employment to you.",
        "Following our recruitment and selection process, we would",
        "like to welcome you to our organization.",
        "",
        "Your employment details are provided below:"
    ]

    y = height - 285

    for line in lines:
        pdf.drawString(45, y, line)
        y -= 19

    # Employment details box

    box_y = height - 530

    pdf.setFillColor(colors.HexColor("#f1f5f9"))
    pdf.roundRect(
        45, box_y, width - 90, 145, 10,
        fill=1, stroke=0
    )

    pdf.setFillColor(colors.HexColor("#0f172a"))

    details = [
        ("Candidate", candidate.name),
        ("Designation", offer.designation),
        ("Annual Salary", f"INR {offer.salary:,.2f}"),
        ("Joining Date", offer.joining_date.strftime("%d %B %Y"))
    ]

    y = box_y + 115

    for label, value in details:

        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(60, y, label)

        pdf.setFont("Helvetica", 11)
        pdf.drawString(175, y, str(value))

        y -= 30

    # Closing statement

    pdf.setFont("Helvetica", 11)

    closing = [
        "This offer is subject to verification of the required documents",
        "and completion of the organization's onboarding procedures.",
        "",
        "We look forward to welcoming you to our team.",
        "",
        "Best regards,"
    ]

    y = height - 565

    for line in closing:
        pdf.drawString(45, y, line)
        y -= 18

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(45, y - 8, "Human Resources Department")

    pdf.setFont("Helvetica", 10)
    pdf.drawString(45, y - 25, "TalentFlow")

    # Footer

    pdf.setStrokeColor(colors.HexColor("#cbd5e1"))
    pdf.line(45, 55, width - 45, 55)

    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.setFont("Helvetica", 9)

    pdf.drawCentredString(
        width / 2, 38,
        "Confidential | Digitally generated using TalentFlow"
    )

    pdf.save()

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"TalentFlow_Offer_{offer.id}.pdf",
        mimetype="application/pdf"
    )


@main.route("/offers/status/<int:id>", methods=["POST"])
@login_required
def update_offer_status(id):

    offer = db.get_or_404(OfferLetter, id)
    candidate = db.get_or_404(Candidate, offer.candidate_id)

    status = request.form.get("status")

    if offer.status == "Pending":

        if status == "Accepted":

            offer.status = "Accepted"
            candidate.status = "Hired"

            existing = Onboarding.query.filter_by(
                candidate_id=candidate.id
            ).first()

            if not existing:

                onboarding_record = Onboarding(
                    candidate_id=candidate.id,
                    status="Pending"
                )

                db.session.add(onboarding_record)

            db.session.commit()

            flash(
                "Offer accepted! Onboarding initiated automatically.",
                "success"
            )

        elif status == "Declined":

            offer.status = "Declined"
            candidate.status = "Shortlisted"

            db.session.commit()

            flash("Offer marked as declined.", "success")

    return redirect(url_for("main.offers"))


@main.route("/offers/delete/<int:id>", methods=["POST"])
@login_required
def delete_offer(id):

    offer = db.get_or_404(OfferLetter, id)

    if offer.status == "Accepted":

        flash("Accepted offers cannot be deleted.", "danger")

        return redirect(url_for("main.offers"))

    candidate = db.get_or_404(Candidate, offer.candidate_id)

    if offer.status == "Pending" and candidate.status == "Offered":
        candidate.status = "Shortlisted"

    db.session.delete(offer)
    db.session.commit()

    flash("Offer letter deleted successfully!", "success")

    return redirect(url_for("main.offers"))

# Paperless Onboarding Module

from app.models import Document

DOCUMENT_TYPES = [
    "Identity Proof",
    "Educational Certificate",
    "Address Proof",
    "Experience Certificate",
    "Other"
]


def document_folder():
    folder = os.path.join(
        current_app.root_path, "..", "uploads", "documents"
    )

    os.makedirs(folder, exist_ok=True)

    return folder


def onboarding_progress(record):

    tasks = [
        record.document_verified,
        record.orientation_completed,
        record.equipment_assigned
    ]

    return round(sum(bool(task) for task in tasks) / 3 * 100)


def refresh_onboarding(record):

    documents = Document.query.filter_by(
        onboarding_id=record.id
    ).all()

    record.document_verified = bool(documents) and all(
        document.verified for document in documents
    )

    progress = onboarding_progress(record)

    if progress == 100:
        record.status = "Completed"

    elif progress > 0 or documents:
        record.status = "In Progress"

    else:
        record.status = "Pending"


@main.route("/onboarding")
@login_required
def onboarding():

    records = db.session.query(
        Onboarding, Candidate
    ).join(
        Candidate,
        Onboarding.candidate_id == Candidate.id
    ).order_by(
        Onboarding.id.desc()
    ).all()

    return render_template(
        "onboarding.html",
        records=records,
        progress=onboarding_progress
    )


@main.route("/onboarding/<int:id>")
@login_required
def onboarding_details(id):

    record = db.get_or_404(Onboarding, id)

    candidate = db.get_or_404(
        Candidate, record.candidate_id
    )

    documents = Document.query.filter_by(
        onboarding_id=id
    ).all()

    return render_template(
        "onboarding_details.html",
        record=record,
        candidate=candidate,
        documents=documents,
        document_types=DOCUMENT_TYPES,
        progress=onboarding_progress(record)
    )


@main.route("/onboarding/<int:id>/tasks", methods=["POST"])
@login_required
def update_onboarding_tasks(id):

    record = db.get_or_404(Onboarding, id)

    record.orientation_completed = (
        request.form.get("orientation_completed") == "on"
    )

    record.equipment_assigned = (
        request.form.get("equipment_assigned") == "on"
    )

    refresh_onboarding(record)

    db.session.commit()

    flash("Onboarding tasks updated successfully!", "success")

    return redirect(
        url_for("main.onboarding_details", id=id)
    )


@main.route("/onboarding/<int:id>/upload", methods=["POST"])
@login_required
def upload_document(id):

    record = db.get_or_404(Onboarding, id)

    document_type = request.form.get("document_type")

    file = request.files.get("document")

    if document_type not in DOCUMENT_TYPES:
        flash("Select a valid document type.", "danger")
        return redirect(url_for("main.onboarding_details", id=id))

    if not file or not file.filename:
        flash("Please select a document.", "danger")
        return redirect(url_for("main.onboarding_details", id=id))

    filename = secure_filename(file.filename)

    if not filename.lower().endswith(".pdf"):
        flash("Only PDF documents are allowed.", "danger")
        return redirect(url_for("main.onboarding_details", id=id))

    if file.stream.read(5) != b"%PDF-":
        flash("The selected file is not a valid PDF.", "danger")
        return redirect(url_for("main.onboarding_details", id=id))

    file.stream.seek(0)

    filename = uuid4().hex + "_" + filename[-180:]

    file.save(
        os.path.join(document_folder(), filename)
    )

    document = Document(
        onboarding_id=id,
        document_type=document_type,
        file_path=filename,
        verified=False
    )

    db.session.add(document)
    db.session.flush()

    refresh_onboarding(record)

    db.session.commit()

    flash("Document uploaded successfully!", "success")

    return redirect(
        url_for("main.onboarding_details", id=id)
    )


@main.route("/onboarding/document/<int:id>/download")
@login_required
def download_document(id):

    document = db.get_or_404(Document, id)

    return send_from_directory(
        document_folder(),
        document.file_path,
        as_attachment=True
    )


@main.route("/onboarding/document/<int:id>/verify", methods=["POST"])
@login_required
def verify_document(id):

    document = db.get_or_404(Document, id)

    record = db.get_or_404(
        Onboarding, document.onboarding_id
    )

    document.verified = not document.verified

    refresh_onboarding(record)

    db.session.commit()

    flash("Document verification updated!", "success")

    return redirect(
        url_for("main.onboarding_details", id=record.id)
    )


@main.route("/onboarding/document/<int:id>/delete", methods=["POST"])
@login_required
def delete_document(id):

    document = db.get_or_404(Document, id)

    record = db.get_or_404(
        Onboarding, document.onboarding_id
    )

    path = os.path.join(
        document_folder(), document.file_path
    )

    db.session.delete(document)
    db.session.flush()

    refresh_onboarding(record)

    db.session.commit()

    if os.path.isfile(path):
        os.remove(path)

    flash("Document deleted successfully!", "success")

    return redirect(
        url_for("main.onboarding_details", id=record.id)
    )
