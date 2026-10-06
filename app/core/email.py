import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_booking_confirmation(
    recipient: str,
    booking_code: str,
    parking_name: str,
    parking_address: str,
    license_plate: str,
) -> None:
    if not settings.EMAIL_ENABLED:
        return
    if not all((settings.SMTP_HOST, settings.SMTP_USER, settings.SMTP_PASSWORD, settings.SMTP_FROM)):
        raise RuntimeError("EMAIL_ENABLED=true nhưng cấu hình SMTP chưa đầy đủ")

    message = EmailMessage()
    message["Subject"] = f"Ma dat cho Smart Parking: {booking_code}"
    message["From"] = settings.SMTP_FROM
    message["To"] = recipient
    message.set_content(
        "Dat cho cua ban da duoc tao thanh cong.\n\n"
        f"Bai do: {parking_name}\n"
        f"Dia chi: {parking_address}\n"
        f"Bien so: {license_plate}\n"
        f"Ma dat cho: {booking_code}\n"
        "Thoi gian giu cho: 15 phut.\n"
        "Vui long dung ma dat cho va so dien thoai khi check-in."
    )

    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(message)
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(message)

    logger.info("Booking confirmation email sent to %s", recipient)
