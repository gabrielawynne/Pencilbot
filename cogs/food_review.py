import asyncio
import os
import discord
from discord.ext import commands
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

def track_usage(bot, response):
    usage = bot.config.setdefault("usage", {"prompt_tokens": 0, "completion_tokens": 0})
    usage["prompt_tokens"] += response.usage.prompt_tokens
    usage["completion_tokens"] += response.usage.completion_tokens
    bot.save_config()

class FoodReview(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.ai = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.off_topic_streak = 0
        self.off_topic_messages = []

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot:
            return

        if message.channel.id != self.bot.config.get("food_channel"):
            return

        has_food_image = any(
            a.content_type and "image" in a.content_type
            for a in message.attachments
        )

        if not has_food_image:
            self.off_topic_streak += 1
            if message.content:
                self.off_topic_messages.append(f"{message.author.display_name}: {message.content}")
            if self.off_topic_streak >= 4:
                self.off_topic_streak = 0
                context = "\n".join(self.off_topic_messages)
                self.off_topic_messages = []
                async with message.channel.typing():
                    try:
                        response = await asyncio.to_thread(
                            self.ai.chat.completions.create,
                            model="gpt-4o-mini",
                            messages=[
                                {
                                    "role": "system",
                                    "content": (
                                        "You are a witty food-obsessed bot moderating a food-only Discord channel. "
                                        "People are going off-topic. Write one short, clever message (max 2 sentences) "
                                        "referencing what they were actually talking about, then redirect them back to food. "
                                        "Be funny but not mean. No emojis."
                                    )
                                },
                                {
                                    "role": "user",
                                    "content": f"These are the off-topic messages:\n{context}"
                                }
                            ]
                        )
                        track_usage(self.bot, response)
                        reply = response.choices[0].message.content
                    except Exception:
                        reply = "This channel is for food posts only. Please keep the chat on topic."
                await message.channel.send(reply)
            return

        # Food images reset the off-topic streak; meals are no longer AI-rated.
        self.off_topic_streak = 0
        self.off_topic_messages = []

async def setup(bot):
    await bot.add_cog(FoodReview(bot))
