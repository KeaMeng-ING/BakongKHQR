from bakong_khqr import KHQR
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

khqr = KHQR(os.getenv('BAKONG_KEY'))

qr_string = khqr.create_qr(
    bank_account="keameng_ing@aclb",
    merchant_name="KEA MENG Ing",
    merchant_city="Phnom Penh",
    amount=100.00,
    currency="KHR",  # KHR or USD
    store_label="Kea MengStore001",
    phone_number="+85517868882",
    bill_number="TRX123456789",
    terminal_label="WebQR",
    static=False
)

print("QR String: ", qr_string)


# deeplink = khqr.generate_deeplink(
#     qr=qr_string,
#     callback="https://your-callback-url.com/notify",
#     appIconUrl="https://your-website.com/icon.png",
#     appName="YourAppName"
# )

# print("Deeplink: ", deeplink)


# md_5 = khqr.generate_md5(qr_string)

# print("MD5 Hash: ", md_5)
# # print("MD5 Hash: ", "661da7758b3ed434e47c470a881c7bd6")

check_result = khqr.check_payment(
   md5="8b0ed1a7e7f3aacb2a15a784ff4448a1"
)

print("Check Payment Status Result: ", check_result)

# khqr_image = khqr.qr_image(
#     qr=qr_string,
#     output_path="khqr_image.png",
#     format="png", 
# )

# print("QR Image Path: ", khqr_image)