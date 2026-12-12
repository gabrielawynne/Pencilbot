import json
import os
from datetime import datetime, timezone

import discord
from discord.ext import commands

# Only these Discord users may use !warn.
WARNERS = {581658926211137537}

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WARN_FILE = os.path.join(BASE_DIR, "warnings.json")


def load_warnings():
    try:
        with open(WARN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_warnings(data):
    with open(WARN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class Warn(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.guild_only()
    async def warn(self, ctx, member: discord.Member = None, *, reason: str = None):
        if ctx.author.id not in WARNERS:
            await ctx.reply("You're not allowed to use !warn.")
            return
        if member is None or not reason:
            await ctx.reply("Usage: `!warn @member reason`")
            return
        if member.bot:
            await ctx.reply("You can't warn a bot.")
            return

        data = load_warnings()
        key = f"{ctx.guild.id}:{member.id}"
        entries = data.setdefault(key, [])
        entries.append({
            "by": ctx.author.id,
            "reason": reason,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        save_warnings(data)
        count = len(entries)

        embed = discord.Embed(
            title="⚠️ Warning",
            description=f"{member.mention} has been warned.",
            color=0xfaa61a,
        )
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.add_field(name="Total warnings", value=str(count), inline=True)
        embed.set_footer(text=f"Warned by {ctx.author.display_name}")
        await ctx.send(content=member.mention, embed=embed)

        try:
            await member.send(
                f"You were warned in **{ctx.guild.name}**.\n"
                f"Reason: {reason}\n"
                f"Total warnings: {count}"
            )
        except discord.HTTPException:
            pass  # DMs closed

    @warn.error
    async def warn_error(self, ctx, error):
        if isinstance(error, commands.MemberNotFound):
            await ctx.reply("I couldn't find that member. Usage: `!warn @member reason`")
        else:
            raise error


async def setup(bot):
    await bot.add_cog(Warn(bot))
