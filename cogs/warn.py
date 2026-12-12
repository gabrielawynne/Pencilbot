import json
import os
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

# Only these Discord users may use /warn.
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
        self.synced = False

    @commands.Cog.listener()
    async def on_ready(self):
        # Sync slash commands per guild so they show up right away
        # (global sync can take up to an hour).
        if self.synced:
            return
        self.synced = True
        for guild in self.bot.guilds:
            try:
                self.bot.tree.copy_global_to(guild=guild)
                await self.bot.tree.sync(guild=guild)
            except discord.HTTPException as e:
                print(f"slash sync failed for {guild.name}: {e}")

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        self.bot.tree.copy_global_to(guild=guild)
        await self.bot.tree.sync(guild=guild)

    @app_commands.command(name="warn", description="Warn a member")
    @app_commands.describe(member="Who to warn", reason="Why they are being warned")
    @app_commands.guild_only()
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        if interaction.user.id not in WARNERS:
            await interaction.response.send_message("You're not allowed to use /warn.", ephemeral=True)
            return
        if member.bot:
            await interaction.response.send_message("You can't warn a bot.", ephemeral=True)
            return

        data = load_warnings()
        key = f"{interaction.guild.id}:{member.id}"
        entries = data.setdefault(key, [])
        entries.append({
            "by": interaction.user.id,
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
        embed.set_footer(text=f"Warned by {interaction.user.display_name}")
        await interaction.response.send_message(content=member.mention, embed=embed)

        try:
            await member.send(
                f"You were warned in **{interaction.guild.name}**.\n"
                f"Reason: {reason}\n"
                f"Total warnings: {count}"
            )
        except discord.HTTPException:
            pass  # DMs closed


async def setup(bot):
    await bot.add_cog(Warn(bot))
