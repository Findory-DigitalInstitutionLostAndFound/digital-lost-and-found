from pathlib import Path
import easyocr
from app.core.pii import create_pii_analyzer
from app.service.image_redaction_service import redact_sensitive_areas

script_dir = Path(__file__).parent
input_dir = script_dir / "test_redaction_input"
output_dir = script_dir / "test_redaction_output"
output_dir.mkdir(exist_ok=True)

reader = easyocr.Reader(["en"], gpu=False)  # or whatever languages your app uses
analyzer = create_pii_analyzer()

ID_NAME_MARKERS = (
    "student_card",
    "hetu_card",
    "id",
    "passport",
    "license",
    "licence",
    "henkilo",
    "qr_code_id",
)

for img_path in sorted(input_dir.iterdir()):
    if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        continue

    name_lower = img_path.name.lower()
    force_all = any(marker in name_lower for marker in ID_NAME_MARKERS)

    img_bytes = img_path.read_bytes()
    redacted_bytes = redact_sensitive_areas(
        img_bytes=img_bytes,
        reader=reader,
        analyzer=analyzer,
        force_redact_all_text=force_all,
    )
    (output_dir / f"{img_path.stem}_redacted.jpg").write_bytes(redacted_bytes)
    print(f"Processed {img_path.name}  force_all={force_all}")