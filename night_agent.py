import os
import subprocess
import time
import requests
from google import genai
from playwright.sync_api import sync_playwright

STATUS_URL = "https://exam.sanand.workers.dev/night-chart-status?email=24f3002050%40ds.study.iitm.ac.in&quizSign=v2.1795863189.u73fXp2BuaqY%2FFp5Jhp0xJPr8zFRoGPBmwis2wrihyjzFcfm0VHOkzzneHQAOT5St2mFldNuL2NXnDLwSfN4QJ52UCHI0jjRIup0clD0ZU%2BrQrGtjkVsl%2BdHUsTrpIgCRp2JkGaTB1MQALbUQWHWjJapggNHoZs%2BsdCyQx7Qz6lPg11L2bFbcWzlIePm%2BsEZHotwJDAtKCidpzUPDwdU0vyFzvDW0gGQOfF2Ea1sBwBMn7%2BpUSCp4ruKZvxATRD26UTqUyWsgj5sen1tmfOtYojD2cpk8Xh61SEmcyFz%2BgG1sbZME8zj9unTgFpmaLKyfBh98mXJIpgSam%2BcYGQ%2FoQ%3D%3D&questionId=q-night-chart-server"
GA6_URL = "https://exam.sanand.workers.dev/tds-2026-09-ga6"

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "adithya782")
GITHUB_PAGES_URL = f"https://{REPO_OWNER}.github.io/tds-ga6-chart/"
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

def check_and_solve():
    res = requests.get(STATUS_URL, timeout=15).json()
    print(f"Status check: active={res.get('active')}, score={res.get('score')}")

    # Stop immediately if already solved or not yet open
    if res.get("score", 0) >= 1 or not res.get("active"):
        return

    print("Chart is ACTIVE! Launching Playwright + Gemini...")
    client = genai.Client(api_key=GEMINI_API_KEY)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state="state.json")
        page = context.new_page()
        page.goto(GA6_URL, wait_until="networkidle")
        page.wait_for_timeout(4000)

        page.screenshot(path="q2_live.png", full_page=True)
        question_text = page.inner_text("body")

        uploaded = client.files.upload(file="q2_live.png")
        prompt = f"""
        Look at Question 2 ('The chart without a CSV') in this screenshot and page text:
        {question_text}

        Read the chart values carefully and output ONLY the exact file content requested
        (e.g., raw CSV if it asks for a CSV file, or complete standalone index.html if it asks for a webpage/chart).
        Do not include markdown code fences.
        """
        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=[uploaded, prompt],
        )

        filename = "index.html" if "<html" in response.text.lower() else "data.csv"
        out_path = os.path.join(REPO_DIR, filename)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(response.text.strip())

        # Commit & push generated file to GitHub (triggers GitHub Pages build)
        subprocess.run(["git", "config", "user.name", "github-actions[bot]"], cwd=REPO_DIR, check=True)
        subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], cwd=REPO_DIR, check=True)
        subprocess.run(["git", "add", filename], cwd=REPO_DIR, check=True)
        subprocess.run(["git", "commit", "-m", f"Auto-submit {filename}"], cwd=REPO_DIR, check=True)
        subprocess.run(["git", "push"], cwd=REPO_DIR, check=True)

        # Wait 25s for GitHub Pages / raw CDN to publish
        time.sleep(25)

        submit_url = (
            f"https://raw.githubusercontent.com/{REPO_OWNER}/tds-ga6-chart/main/{filename}"
            if filename == "data.csv"
            else GITHUB_PAGES_URL
        )
        q2_input = page.locator("input[type='url'], input[type='text']").last
        q2_input.fill(submit_url)

        page.get_by_role("button", name="Check").last.click()
        page.wait_for_timeout(5000)
        page.get_by_role("button", name="Save").last.click()
        page.wait_for_timeout(5000)

        page.screenshot(path="q2_submitted.png", full_page=True)
        print("Submission complete!")
        context.close()

if __name__ == "__main__":
    check_and_solve()