import qrcode
import io
import base64


def generate_qr_code_base64(data_string: str) -> str:
    """
    Generate a QR code as a base64 encoded data URI.
    Works seamlessly without saving local files, fully self-contained.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(data_string)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#244B3C", back_color="#F8F7F2")
    
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    b64_str = base64.b64encode(buffer.getvalue()).decode('utf-8')
    return f"data:image/png;base64,{b64_str}"
