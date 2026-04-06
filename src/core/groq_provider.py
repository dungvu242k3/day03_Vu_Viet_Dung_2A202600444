import os
from typing import Dict, Any, Optional
from groq import Groq


# Giả sử đây là class base của bạn (nếu bạn đã định nghĩa nó ở file khác,
# bạn có thể import nó vào thay vì viết lại ở đây).
class LLMProvider:
    def generate(
        self, prompt: str, system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        raise NotImplementedError


class GroqProvider(LLMProvider):
    def __init__(
        self, model_name: str = "qwen/qwen3-32b", api_key: Optional[str] = None
    ):
        """
        Khởi tạo Groq API Provider.
        Llama 3 70B là mô hình mã nguồn mở tốt nhất hiện tại cho suy luận logic (ReAct).
        """
        self.model_name = model_name
        self.api_key = api_key or os.getenv("GROQ_API_KEY")

        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY không được tìm thấy. Vui lòng kiểm tra file .env của bạn."
            )

        self.client = Groq(api_key=self.api_key)

    def generate(
        self, prompt: str, system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Thực hiện API call tới Groq.
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        try:
            chat_completion = self.client.chat.completions.create(
                messages=messages,
                model=self.model_name,
                # Giữ temperature thấp (0.1) rất quan trọng với ReAct Agent
                # Nó giúp mô hình không bị "ảo giác" và tuân thủ chặt chẽ định dạng Action/Observation
                temperature=0.1,
                max_tokens=2048,
            )
            response_text = chat_completion.choices[0].message.content

            return {"content": response_text, "provider": f"Groq ({self.model_name})"}
        except Exception as e:
            # Bắt lỗi an toàn để vòng lặp ReAct không bị crash hoàn toàn
            error_msg = f"Error during Groq API call: {str(e)}"
            print(f"\n[Provider Error] {error_msg}")
            return {"content": error_msg, "provider": "Groq Error"}
