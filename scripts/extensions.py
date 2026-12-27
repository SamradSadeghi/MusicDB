from seleniumwire import webdriver
import brotli
import gzip
import json


def dynamicopen(url):
    """Fetch the browse response from YouTube Music using a local Chrome session."""
    def interceptor(request):
        if request.path.endswith(('.png', '.jpg', '.gif', '.css', '.woff', '.ttf')):
            request.abort()

    options = webdriver.ChromeOptions()
    options.page_load_strategy = "none"   # don't wait for full page load
    options.add_argument("--window-size=800,600")

    driver = webdriver.Chrome(options=options)
    try:
        driver.request_interceptor = interceptor

        driver.get(url)

        # Wait up to 30 seconds for the browse XHR
        request = driver.wait_for_request(r"browse\?prettyPrint=false", timeout=30)
        print(request.url)
        if request.response is None:
            raise RuntimeError("The browser received no response for the browse request.")
        body = request.response.body
        encoding = request.response.headers.get("Content-Encoding", "").lower()

        if encoding == "br":
            js = brotli.decompress(body).decode()
        elif encoding == "gzip":
            js = gzip.decompress(body).decode()
        else:
            js = body.decode()

        return json.loads(js)
    finally:
        driver.quit()