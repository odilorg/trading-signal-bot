import base64
import json
from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_MODEL
from prompts import TRADING_SYSTEM_PROMPT


client = OpenAI(api_key=OPENAI_API_KEY)


def encode_image_to_base64(image_bytes: bytes) -> str:
    """Convert image bytes to base64 string."""
    return base64.b64encode(image_bytes).decode("utf-8")


def analyze_charts(images: list[bytes], user_message: str = "") -> dict:
    """
    Analyze multiple chart images using OpenAI Vision API.

    Args:
        images: List of image bytes (chart screenshots)
        user_message: Optional user message/question about the charts

    Returns:
        Parsed JSON response with trading signal
    """
    # Build the content array with all images
    if user_message:
        user_text = f"{user_message}\n\nAnalyze the chart(s) and provide your trading signal."
    elif len(images) == 1:
        user_text = "Analyze this chart screenshot containing multiple timeframes and provide your trading signal."
    else:
        user_text = f"Analyze the following {len(images)} chart images (multiple timeframes) and provide your trading signal."

    content = [
        {
            "type": "text",
            "text": user_text
        }
    ]

    # Add each image to the content
    for i, image_bytes in enumerate(images):
        base64_image = encode_image_to_base64(image_bytes)
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{base64_image}",
                "detail": "high"
            }
        })

    # Call OpenAI API
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": TRADING_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": content
            }
        ],
        max_tokens=1000,
        temperature=0.1  # Low temperature for consistent analysis
    )

    # Extract the response text
    response_text = response.choices[0].message.content.strip()

    # Parse JSON from response
    try:
        # Try to extract JSON if wrapped in markdown code blocks
        if "```json" in response_text:
            json_str = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            json_str = response_text.split("```")[1].split("```")[0].strip()
        else:
            json_str = response_text

        result = json.loads(json_str)
    except json.JSONDecodeError:
        # If parsing fails, return a structured error response
        result = {
            "direction": "NO_TRADE",
            "entry_price": None,
            "stop_loss": None,
            "tp1": None,
            "tp2": None,
            "tp_final": None,
            "reasoning": f"Failed to parse AI response. Raw: {response_text[:200]}..."
        }

    return result


def format_signal_message(analysis: dict) -> str:
    """
    Format the analysis result into a readable Telegram message.

    Args:
        analysis: Parsed JSON response from analyze_charts

    Returns:
        Formatted string for Telegram
    """
    direction = analysis.get("direction", "NO_TRADE")

    # Direction emoji
    if direction == "BUY":
        signal_emoji = "🟢 LONG"
    elif direction == "SELL":
        signal_emoji = "🔴 SHORT"
    else:
        signal_emoji = "⚪ NO TRADE"

    # HTF bias emoji
    htf_bias = analysis.get("htf_bias", "")
    if htf_bias == "Bullish":
        bias_emoji = "🟢 Bullish"
    elif htf_bias == "Bearish":
        bias_emoji = "🔴 Bearish"
    else:
        bias_emoji = "⚪ Neutral/Unclear"

    # Build message
    lines = [
        "📊 *ANALYSIS COMPLETE*",
        "",
        f"*Signal:* {signal_emoji}",
        f"*HTF Bias:* {bias_emoji}",
    ]

    if direction in ("BUY", "SELL"):
        entry = analysis.get("entry_price")
        sl = analysis.get("stop_loss")
        tp1 = analysis.get("tp1")
        tp2 = analysis.get("tp2")
        tp_final = analysis.get("tp_final")

        lines.extend([
            "",
            "*Trade Setup:*",
            f"  Entry: `{entry}`" if entry else "  Entry: N/A",
            f"  Stop Loss: `{sl}`" if sl else "  Stop Loss: N/A",
            f"  TP1: `{tp1}`" if tp1 else "  TP1: N/A",
            f"  TP2: `{tp2}`" if tp2 else "  TP2: N/A",
            f"  TP Final: `{tp_final}`" if tp_final else "  TP Final: N/A",
        ])

    # HTF Analysis
    htf_analysis = analysis.get("htf_analysis", "")
    if htf_analysis:
        lines.extend([
            "",
            "*📈 HTF (Daily/H4):*",
            htf_analysis
        ])

    # MTF Analysis
    mtf_analysis = analysis.get("mtf_analysis", "")
    if mtf_analysis:
        lines.extend([
            "",
            "*📊 MTF (H1/M30):*",
            mtf_analysis
        ])

    # LTF Analysis
    ltf_analysis = analysis.get("ltf_analysis", "")
    if ltf_analysis:
        lines.extend([
            "",
            "*🔍 LTF (M15/M5):*",
            ltf_analysis
        ])

    # Key Levels
    key_levels = analysis.get("key_levels", {})
    if key_levels and any(key_levels.get(k) for k in ["resistance", "support", "liquidity_targets"]):
        lines.append("")
        lines.append("*🎯 Key Levels:*")
        if key_levels.get("resistance"):
            lines.append(f"  Resistance: {', '.join(str(x) for x in key_levels['resistance'])}")
        if key_levels.get("support"):
            lines.append(f"  Support: {', '.join(str(x) for x in key_levels['support'])}")
        if key_levels.get("liquidity_targets"):
            lines.append(f"  Liquidity: {', '.join(str(x) for x in key_levels['liquidity_targets'])}")

    # Final reasoning
    reasoning = analysis.get("reasoning", "No reasoning provided.")
    lines.extend([
        "",
        "*💡 Summary:*",
        reasoning
    ])

    return "\n".join(lines)
