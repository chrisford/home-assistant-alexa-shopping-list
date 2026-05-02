#!/usr/bin/env python3

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import platform
import requests
import zipfile
import os
import tempfile
import stat
import subprocess
import shutil

WAIT_TIMEOUT = 30
CHROME_FOR_TESTING_API = "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json"

OS_SETTINGS = {
    "windows": {
        "platform": "win64",
        "chrome_binary_path": "chrome.exe",
        "chromedriver_binary_path": "chromedriver.exe",
    },
    "linux": {
        "platform": "linux64",
        "chrome_binary_path": "chrome",
        "chromedriver_binary_path": "chromedriver",
    },
    "mac": {
        "platform": "mac-x64",
        "chrome_binary_path": "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chromedriver_binary_path": "chromedriver",
    },
    "mac-arm": {
        "platform": "mac-arm64",
        "chrome_binary_path": "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chromedriver_binary_path": "chromedriver",
    }
}

class Authenticator:

    def __init__(self, amazon_url: str = "amazon.co.uk"):
        self.amazon_url = amazon_url


    def __del__(self):
        self._clear_driver()

    # ============================================================
    # Selenium


    def _open_browser(self):
        user_agent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"

        chrome_options = Options()
        chrome_options.add_argument("window-size=1366,768")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument(f"--user-agent={user_agent}")
        chrome_options.binary_location = self._get_chromium_sub_path("chrome_binary_path")

        service = webdriver.ChromeService(executable_path=self._get_chromium_sub_path("chromedriver_binary_path"))
        self.driver = webdriver.Chrome(service=service, options=chrome_options)

        self._selenium_get("https://www." + self.amazon_url, (By.TAG_NAME, 'body'))


    def _clear_driver(self):
        if hasattr(self, "driver"):
            self.driver.close()


    def _selenium_wait_element(self, element: tuple):
        WebDriverWait(self.driver, WAIT_TIMEOUT).until(EC.presence_of_element_located(element))


    def _selenium_wait_page_ready(self):
        WebDriverWait(self.driver, WAIT_TIMEOUT).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )


    def _selenium_get(self, url: str, wait_for_element: tuple = None, wait_for_page_load: bool = False):
        self.driver.get(url)

        if wait_for_element is not None:
            self._selenium_wait_element(wait_for_element)

        if wait_for_page_load:
            self._selenium_wait_page_ready()


    def _get_session_data(self):
        return self.driver.get_cookies()

    # ============================================================
    # Config data


    def _get_os(self):
        os_name = platform.system()

        if os_name == "Windows":
            return "windows"
        elif os_name == "Darwin":
            cpu_arch = platform.machine()
            if cpu_arch == "arm64":
                return "mac-arm"
            elif cpu_arch == "x86_64":
                return "mac"
        elif os_name == "Linux":
            return "linux"

        raise Exception("Unable to detect OS and architecture")


    def _get_os_config_value(self, key):
        return OS_SETTINGS[self._get_os()][key]


    def _ensure_chromium_path(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        chromium_folder = os.path.join(script_dir, "chromium")
        if not os.path.exists(chromium_folder):
            os.makedirs(chromium_folder)
        return chromium_folder


    def _get_chromium_sub_path(self, os_setting):
        if os_setting == "chrome_binary_path":
            bridge = "chromium"
        else:
            bridge = "chromedriver"
        return os.path.join(self._ensure_chromium_path(), bridge, self._get_os_config_value(os_setting))

    # ============================================================
    # Chromium (Chrome for Testing)


    def _get_cft_urls(self):
        print("Fetching latest Chrome for Testing version...", flush=True)
        response = requests.get(CHROME_FOR_TESTING_API, timeout=15)
        if response.status_code != 200:
            raise Exception("Failed to fetch Chrome for Testing version info")
        data = response.json()
        downloads = data['channels']['Stable']['downloads']
        cft_platform = self._get_os_config_value("platform")
        chrome_url = next(d['url'] for d in downloads['chrome'] if d['platform'] == cft_platform)
        driver_url = next(d['url'] for d in downloads['chromedriver'] if d['platform'] == cft_platform)
        print(f"Stable version: {data['channels']['Stable']['version']}", flush=True)
        return chrome_url, driver_url


    def _extract_chromium(self, file_name, extract_as):
        temp_dir = tempfile.mkdtemp()
        base_path = os.path.dirname(file_name)

        if self._get_os().startswith("mac"):
            subprocess.run(["unzip", "-q", file_name, "-d", temp_dir], check=True)
        else:
            with zipfile.ZipFile(file_name, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)

        extracted_dir = next(os.path.join(temp_dir, d) for d in os.listdir(temp_dir) if os.path.isdir(os.path.join(temp_dir, d)))
        dest = os.path.join(base_path, extract_as)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.move(extracted_dir, dest)
        os.rmdir(temp_dir)
        os.remove(file_name)


    def _download_chromium(self):
        chrome_path = self._ensure_chromium_path()
        chrome_url, driver_url = self._get_cft_urls()

        print("Downloading Chrome for Testing...", flush=True)
        response = requests.get(chrome_url, stream=True)
        total = int(response.headers.get('content-length', 0))
        downloaded = 0
        file_name = os.path.join(chrome_path, "chromium.zip")
        with open(file_name, "wb") as f:
            for chunk in response.iter_content(chunk_size=65536):
                f.write(chunk)
                downloaded += len(chunk)
                mb = downloaded // 1024 // 1024
                if total:
                    print(f"\r  {downloaded * 100 // total}% ({mb}MB / {total // 1024 // 1024}MB)", end="", flush=True)
                else:
                    print(f"\r  {mb}MB downloaded", end="", flush=True)
        print()

        print("Extracting Chrome...", flush=True)
        self._extract_chromium(file_name, "chromium")

        if platform.system() == "Darwin":
            subprocess.run(["xattr", "-r", "-d", "com.apple.quarantine", chrome_path], check=False)
            subprocess.run(["chmod", "+x", self._get_chromium_sub_path("chrome_binary_path")], check=True)

        print("Downloading ChromeDriver...", flush=True)
        response = requests.get(driver_url, stream=True)
        total = int(response.headers.get('content-length', 0))
        downloaded = 0
        file_name = os.path.join(chrome_path, "chrome-driver.zip")
        with open(file_name, "wb") as f:
            for chunk in response.iter_content(chunk_size=65536):
                f.write(chunk)
                downloaded += len(chunk)
                mb = downloaded // 1024 // 1024
                if total:
                    print(f"\r  {downloaded * 100 // total}% ({mb}MB / {total // 1024 // 1024}MB)", end="", flush=True)
                else:
                    print(f"\r  {mb}MB downloaded", end="", flush=True)
        print()

        print("Extracting ChromeDriver...", flush=True)
        self._extract_chromium(file_name, "chromedriver")

        driver_path = self._get_chromium_sub_path("chromedriver_binary_path")
        st = os.stat(driver_path)
        os.chmod(driver_path, st.st_mode | stat.S_IEXEC)


    def _reset_chromium(self):
        chromium_dir = self._ensure_chromium_path()
        if os.path.exists(chromium_dir):
            shutil.rmtree(chromium_dir)


    def _ensure_chromium(self):
        chrome_path = self._get_chromium_sub_path("chrome_binary_path")
        driver_path = self._get_chromium_sub_path("chromedriver_binary_path")

        if not os.path.exists(chrome_path) or not os.path.exists(driver_path):
            print("Chrome for Testing not found. Downloading...")
            self._reset_chromium()
            self._download_chromium()
        print("Chrome is ready")

    # ============================================================
    # Perform authentication

    def _confirm(self, message):
        while True:
            input_value = input(message + " (y/N): ")
            if input_value.lower() in ["y", "yes"]:
                return True
            elif input_value.lower() in ["n", "no", ""]:
                return False


    def run(self):
        print("\nTo authenticate with Amazon we need to download Chrome for Testing to your computer")
        print("You will use this browser to log in to your Amazon account")
        print("The resulting session will then be transferred to the sync server")

        if self._confirm("\nDo you want to continue?") == False:
            return None
        self._ensure_chromium()

        print("\nWe will now open the browser for you to log in to Amazon")
        print("Just log in as you normally would, but DO NOT CLOSE THE BROWSER!")
        print("After you have logged in, come back to this window and confirm")
        print("The browser will be closed automatically once you confirm")

        if self._confirm("\nDo you want to continue?") == False:
            return None

        self._open_browser()
        if self._confirm("\nAre you logged in to your Amazon account?") == True:
            return self._get_session_data()
        return None

    # ============================================================
