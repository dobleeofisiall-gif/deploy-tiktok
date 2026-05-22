from flask import Flask, request, Response
import requests
from bs4 import BeautifulSoup
import json
app = Flask(__name__)
CORS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
    'Pragma': 'no-cache',
    'Expires': '0'
}
def json_response(data, status=200):
    return Response(
        json.dumps(data, indent=2),
        status=status,
        headers={'Content-Type': 'application/json', **CORS}
    )
def obtener_enlaces_tiktok(tiktok_url):
    base_url = "https://savetik.cc/en/download-tiktok-mp3"
    api_url = "https://savetik.cc/en/download"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": base_url,
        "Accept": "application/json"
    }
    try:
        with requests.Session() as session:
            response = session.get(base_url, headers=headers, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            csrf_input = soup.find('input', {'name': 'csrf_token'})
            if not csrf_input:
                raise Exception("CSRF token not found")
            csrf_token = csrf_input.get('value')
            payload = {
                "csrf_token": csrf_token,
                "url": tiktok_url,
                "type": "mp3"
            }
            ajax_headers = headers.copy()
            ajax_headers.update({
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
            })
            api_response = session.post(api_url, data=payload, headers=ajax_headers, timeout=15)
            api_response.raise_for_status()
            data = api_response.json()
            if data.get("status") != 0:
                raise Exception("Download failed")
            html_resultado = data.get("html", "")
            soup_resultado = BeautifulSoup(html_resultado, 'html.parser')
            select_element = soup_resultado.find('select', {'id': 'formatselect'})
            if not select_element:
                raise Exception("No download links found")
            enlaces = {}
            for option in select_element.find_all('option'):
                formato = option.text.strip()
                valor_json = option.get('value')
                try:
                    data_urls = json.loads(valor_json)
                    enlaces[formato] = data_urls.get("URL", [])
                except:
                    enlaces[formato] = []
            audio_url = enlaces.get("MP3", [None])[0]
            video_url = enlaces.get("MP4", [None])[0] or enlaces.get("MP4 Watermark", [None])[0]
            return audio_url, video_url
    except requests.exceptions.Timeout:
        raise Exception("Request timeout")
    except Exception as e:
        raise Exception(str(e))
def buscar_tiktok(query):
    try:
        response = requests.post(
            "https://tikwm.com/api/feed/search",
            data={
                "keywords": query,
                "count": 10,
                "cursor": 0,
                "HD": 1,
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "Cookie": "current_language=en",
                "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36",
            },
            timeout=15
        )
        response.raise_for_status()
        result = response.json()
        videos = result.get("data", {}).get("videos", [])
        if not videos:
            raise Exception("No videos found")
        return [
            {
                "title": v.get("title", ""),
                "video": f"https://www.tiktok.com/@{v.get('author', {}).get('unique_id', '')}/video/{v.get('video_id', '')}",
            }
            for v in videos
        ]
    except requests.exceptions.Timeout:
        raise Exception("Request timeout")
    except Exception as e:
        raise Exception(str(e))
@app.route('/download', methods=['GET', 'OPTIONS'])
def download():
    if request.method == 'OPTIONS':
        return '', 204, CORS
    url = request.args.get('url')
    if not url or not url.strip():
        return json_response({"success": False, "message": "Invalid or missing TikTok URL"}, 400)
    if "tiktok.com" not in url.lower():
        return json_response({"success": False, "message": "Invalid or missing TikTok URL"}, 400)
    try:
        audio_url, video_url = obtener_enlaces_tiktok(url)
        return json_response({"success": True, "audio": audio_url, "video": video_url}, 200)
    except Exception as e:
        return json_response({"success": False, "message": str(e)}, 400)
@app.route('/search', methods=['GET', 'OPTIONS'])
def search():
    if request.method == 'OPTIONS':
        return '', 204, CORS
    query = request.args.get('query')
    if not query or not query.strip():
        return json_response({"success": False, "message": "Invalid or missing query parameter"}, 400)
    try:
        results = buscar_tiktok(query)
        return json_response({"success": True, "results": results}, 200)
    except Exception as e:
        return json_response({"success": False, "message": str(e)}, 400)
@app.route('/', methods=['GET'])
def index():
    return json_response({
        "service": "TikTok Downloader API",
        "endpoints": {
            "/download": "/download?url=TIKTOK_URL",
            "/search": "/search?query=SEARCH_TERM"
        }
    }, 200)
@app.errorhandler(404)
def not_found(e):
    return json_response({"success": False, "message": "Endpoint not found. Use /download or /search"}, 404)
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
