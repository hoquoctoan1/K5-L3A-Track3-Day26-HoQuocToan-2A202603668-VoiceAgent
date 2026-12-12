"""Kiểm tra Việt hóa tài nguyên tĩnh, không mở trình duyệt hoặc gọi API."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.staticfiles import StaticFiles

from voice_agent.web_ui import VietnamesePrebuiltUI, translate_script


# Tác dụng: bảo đảm bản dịch chỉ đổi nhãn và biểu thức hiển thị trạng thái.
# Input: mã JavaScript có nhãn, enum, endpoint và giá trị lựa chọn kênh truyền.
# Output: nhãn tiếng Việt, các giá trị giao thức và điều kiện so sánh được giữ nguyên.
def test_translation_preserves_transport_values_and_state_logic():
    source = (
        'const button=`Connect`, label="Microphone", transport=`smallwebrtc`;'
        'const state=`connecting`, endpoint=`/start`, key="push-to-talk";'
        "const view={children:[e||`—`,e&&[`authenticating`,`authenticated`,`connecting`]"
        ".includes(e)&&spinner]};"
    )
    translated = translate_script(source, "Trợ lý thử nghiệm")
    assert 'button="Kết nối"' in translated
    assert 'label="Micro"' in translated
    assert '"connecting": "Đang kết nối"' in translated
    for unchanged in (
        "transport=`smallwebrtc`",
        "state=`connecting`",
        "endpoint=`/start`",
        'key="push-to-talk"',
        "[`authenticating`,`authenticated`,`connecting`].includes(e)",
    ):
        assert unchanged in translated


# Tác dụng: xác nhận yêu cầu có ETag bản tiếng Anh vẫn nhận tài nguyên Việt hóa mới.
# Input: tài nguyên mẫu và HTTP cache header cũ, toàn bộ trong thư mục tạm.
# Output: HTML có lang=vi, JS tiếng Việt, ảnh/CSS giữ nội dung và tệp gốc không đổi.
def test_localized_static_resources_ignore_stale_english_etag(tmp_path):
    original_html = '<html lang="en"><head><title>Pipecat UI</title></head></html>'
    original_js = "const connect=`Connect`, device=`Select a microphone`;"
    (tmp_path / "index.html").write_text(original_html, encoding="utf-8")
    (tmp_path / "app.js").write_text(original_js, encoding="utf-8")
    (tmp_path / "style.css").write_text("body{color:red}", encoding="utf-8")
    original_app = FastAPI()
    original_app.mount("/client", StaticFiles(directory=tmp_path, html=True))
    with TestClient(original_app) as client:
        original_etag = client.get("/client/app.js").headers["etag"]
    localized_app = FastAPI()
    localized_app.mount("/client", VietnamesePrebuiltUI(tmp_path, "Trợ lý nhóm VinUni"))
    with TestClient(localized_app) as client:
        page = client.get("/client/")
        script = client.get("/client/app.js", headers={"If-None-Match": original_etag})
        stylesheet = client.get("/client/style.css")
        missing = client.get("/client/missing.js")
        microphone_page = client.get("/client/mic-test")
        microphone_post = client.post("/client/mic-test")
        assessment_page = client.get("/client/cp5")
    assert page.status_code == 200
    assert '<html lang="vi" translate="no" class="notranslate">' in page.text
    assert '<meta name="google" content="notranslate">' in page.text
    assert "<title>Trợ lý nhóm VinUni</title>" in page.text
    assert script.status_code == 200
    assert 'connect="Kết nối"' in script.text
    assert 'device="Chọn micro"' in script.text
    assert script.headers["cache-control"] == "no-store"
    assert stylesheet.text == "body{color:red}"
    assert missing.status_code == 404
    assert microphone_page.status_code == 200
    assert 'id="level-bar"' in microphone_page.text
    assert "Bắt đầu kiểm tra" in microphone_page.text
    assert "getUserMedia" in microphone_page.text
    assert microphone_post.status_code == 405
    assert assessment_page.status_code == 200
    assert assessment_page.text.count('data-question="') == 18
    assert '<iframe src="./"' in assessment_page.text
    assert "<!-- CP5_QUESTIONS -->" not in assessment_page.text
    assert (tmp_path / "app.js").read_text(encoding="utf-8") == original_js
    assert (tmp_path / "index.html").read_text(encoding="utf-8") == original_html
