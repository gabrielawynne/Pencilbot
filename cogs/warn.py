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

    @commands.command(aliases=["warnlb"])
    @commands.guild_only()
    async def warnboard(self, ctx):
        prefix = f"{ctx.guild.id}:"
        counts = sorted(
            ((int(k[len(prefix):]), len(v)) for k, v in load_warnings().items() if k.startswith(prefix) and v),
            key=lambda x: x[1], reverse=True,
        )[:10]
        if not counts:
            await ctx.send("No one has been warned yet.")
            return
        medals = ["🥇", "🥈", "🥉"]
        lines = [f"{medals[i] if i < 3 else f'`{i + 1}.`'} <@{uid}> — **{n}** warning{'s' if n != 1 else ''}"
                 for i, (uid, n) in enumerate(counts)]
        embed = discord.Embed(title="⚠️ Warning Leaderboard", description="\n".join(lines), color=0xfaa61a)
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.command()
    @commands.guild_only()
    async def warnings(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        entries = load_warnings().get(f"{ctx.guild.id}:{member.id}", [])
        if not entries:
            await ctx.send(f"{member.display_name} has no warnings.")
            return
        view = WarningPager(ctx.author.id, member, entries)
        view.message = await ctx.send(embed=view.page(), view=view)

    @warnings.error
    async def warnings_error(self, ctx, error):
        if isinstance(error, commands.MemberNotFound):
            await ctx.reply("I couldn't find that member. Usage: `!warnings [@member]`")
        else:
            raise error


class WarningPager(discord.ui.View):
    """Prev/next buttons that flip through one member's warnings, newest first."""

    def __init__(self, owner_id, member, entries):
        super().__init__(timeout=120)
        self.owner_id = owner_id
        self.member = member
        self.entries = list(reversed(entries))
        self.i = 0
        self.message = None
        self.sync()

    def sync(self):
        self.prev.disabled = self.i == 0
        self.next.disabled = self.i == len(self.entries) - 1

    def page(self):
        e = self.entries[self.i]
        n = len(self.entries)
        embed = discord.Embed(
            title=f"⚠️ Warnings for {self.member.display_name}",
            description=f"Warning **{n - self.i}** of **{n}**",
            color=0xfaa61a,
        )
        embed.add_field(name="Reason", value=e["reason"], inline=False)
        embed.add_field(name="Warned by", value=f"<@{e['by']}>", inline=True)
        when = datetime.fromisoformat(e["at"])
        embed.add_field(name="When", value=discord.utils.format_dt(when, "R"), inline=True)
        embed.set_thumbnail(url=self.member.display_avatar.url)
        return embed

    async def interaction_check(self, interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Run `!warnings` yourself to flip through these.", ephemeral=True)
            return False
        return True

    async def flip(self, interaction, step):
        self.i += step
        self.sync()
        await interaction.response.edit_message(embed=self.page(), view=self)

    @discord.ui.button(label="◀ Newer", style=discord.ButtonStyle.secondary)
    async def prev(self, interaction, button):
        await self.flip(interaction, -1)

    @discord.ui.button(label="Older ▶", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, button):
        await self.flip(interaction, 1)

    async def on_timeout(self):
        if self.message:
            try:
                await self.message.edit(view=None)
            except discord.HTTPException:
                pass


async def setup(bot):
    await bot.add_cog(Warn(bot))
