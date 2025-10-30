import smtplib
from email.message import EmailMessage
from config import EMAIL_USER, EMAIL_PASS


def send_email_with_attachment(recipient_email, pdf_buffer, subject="IoT Report PDF"):
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = EMAIL_USER or "noreply@iotapp.com"
        msg["To"] = recipient_email
        msg.set_content("Attached is your IoT dataset report PDF.")

        msg.add_attachment(pdf_buffer.getvalue(), maintype="application", subtype="pdf", filename="iot_report.pdf")

        with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
            smtp.starttls()
            if EMAIL_USER and EMAIL_PASS:
                smtp.login(EMAIL_USER, EMAIL_PASS)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False
