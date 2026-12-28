"""Gemini API 包裝。API key 讀取環境變數 GEMINI_API_KEY。"""
import os
import time

from google import genai

MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash"


class Gemini:
    def __init__(self):
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit("找不到 GEMINI_API_KEY。請設定環境變數，或先用 --offline 試跑。")
        self.client = genai.Client()

    def _call(self, prompt, config=None, tries=4):
        for i in range(tries):
            try:
                text = self.client.models.generate_content(model=MODEL, contents=prompt, config=config).text
                if text:
                    return text
                raise RuntimeError("模型回傳空白")
            except Exception as e:  # 限流或暫時性錯誤：指數退避
                if i == tries - 1:
                    raise
                print(f"Gemini 呼叫失敗，重試中：{e}")
                time.sleep(5 * 2 ** i)

    def design(self, prompt, schema):
        text = self._call(prompt, {"response_mime_type": "application/json",
                                   "response_json_schema": schema.model_json_schema()})
        return schema.model_validate_json(text)

    def text(self, prompt):
        return self._call(prompt)
