import discord
from discord.ext import commands
import time
from config import COLOR_PRIMARY

class HelpPaginatorView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=180)
        self.bot = bot
        self.current_page = 0
        self.max_pages = 3

        try:
            invite_url = discord.utils.oauth_url(
                self.bot.user.id,
                permissions=discord.Permissions(permissions=36700160)
            )
            self.add_item(discord.ui.Button(label="Undang Bot", emoji="🔗", url=invite_url, row=0))
        except Exception:
            pass

        self.update_buttons()

    def update_buttons(self):
        self.prev_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page >= self.max_pages - 1)

    def build_page_embed(self) -> discord.Embed:
        if self.current_page == 0:
            embed = discord.Embed(
                title="🎵 Pemutaran Musik (Halaman 1/3)",
                description="Prefix utama: `!` (mendukung `m!`, `M!`, `/` Slash Command)",
                color=COLOR_PRIMARY
            )
            embed.add_field(name="🎶 `!p <judul/link>` / `!play`", value="Memutar lagu dari YouTube/Spotify (Playlist & Album).", inline=False)
            embed.add_field(name="🔎 `!search <judul>`", value="Mencari 5 pilihan lagu dan memilih via dropdown menu.", inline=False)
            embed.add_field(name="⏭️ `!skip` / `!stop`", value="Melompati lagu (Instant/Vote) atau menghentikan pemutaran.", inline=False)
            embed.add_field(name="⏸️ `!pause` / `▶️ !resume`", value="Jeda atau melanjutkan pemutaran lagu.", inline=False)
            embed.add_field(name="🎧 `!nowplaying` (`!np`)", value="Detail lagu yang diputar + progress bar visual real-time.", inline=False)
            embed.add_field(name="📋 `!queue` (`!q`)", value="Menampilkan daftar antrean lagu dengan paginasi.", inline=False)
            embed.set_footer(text="Halaman 1/3 — Gunakan tombol ◀️ ▶️ untuk geser menu")
            return embed

        elif self.current_page == 1:
            embed = discord.Embed(
                title="🎛️ Kontrol Pemutaran Audio (Halaman 2/3)",
                description="Pengaturan volume, seek, loop, autoplay, & lirik lagu.",
                color=COLOR_PRIMARY
            )
            embed.add_field(name="🔊 `!vol <1-150>`", value="Mengatur volume pemutaran musik (1-150%).", inline=False)
            embed.add_field(name="⏩ `!seek <mm:ss>`", value="Melompat ke detik atau timestamp tertentu.", inline=False)
            embed.add_field(name="⏮️ `!skipto <no>` / `!prev`", value="Melompat ke nomor antrean / memutar lagu sebelumnya.", inline=False)
            embed.add_field(name="🔁 `!loop` [off/track/queue]", value="Mengatur mode perulangan lagu tunggal atau antrean.", inline=False)
            embed.add_field(name="📻 `!autoplay`", value="Toggle rekomendasi lagu otomatis saat antrean habis.", inline=False)
            embed.add_field(name="📻 `!radio [lofi/indonesia/chill]`", value="Memutar stasiun radio Live 24/7.", inline=False)
            embed.add_field(name="📜 `!lyrics` [judul]", value="Mencari & menampilkan lirik lagu.", inline=False)
            embed.set_footer(text="Halaman 2/3 — Gunakan tombol ◀️ ▶️ untuk geser menu")
            return embed

        else:
            embed = discord.Embed(
                title="📌 Pengaturan Server & Utility (Halaman 3/3)",
                description="Koneksi voice channel, mode 24/7, dan statistik bot.",
                color=COLOR_PRIMARY
            )
            embed.add_field(name="🔊 `!join` / `!leave` (`!dc`)", value="Menghubungkan atau mengeluarkan bot dari Voice Channel.", inline=False)
            embed.add_field(name="📻 `!247`", value="Toggle mode stay 24/7 Voice Channel per server (Admin).", inline=False)
            embed.add_field(name="📌 `!setchannel [#channel]`", value="Atur Voice Channel 24/7 khusus untuk server ini (Admin).", inline=False)
            embed.add_field(name="🤖 `!ping` / `!stats` / `!invite`", value="Cek latency ping, statistik bot, & link invite.", inline=False)
            embed.add_field(name="⚡ Slash Commands (`/`)", value="Semua perintah di atas dapat digunakan via Slash Command `/`.", inline=False)
            embed.set_footer(text="Halaman 3/3 — Gunakan tombol ◀️ ▶️ untuk geser menu")
            return embed

    @discord.ui.button(label="Sebelumnya", emoji="◀️", style=discord.ButtonStyle.primary, row=0)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            embed = self.build_page_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Berikutnya", emoji="▶️", style=discord.ButtonStyle.primary, row=0)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.max_pages - 1:
            self.current_page += 1
            self.update_buttons()
            embed = self.build_page_embed()
            await interaction.response.edit_message(embed=embed, view=self)

class UtilityCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.start_time = time.time()

    @commands.hybrid_command(name="ping")
    async def ping(self, ctx):
        """Tampilkan ping latency bot."""
        latency = round(self.bot.latency * 1000)
        await ctx.send(f"🏓 **Pong!** Latency: `{latency}ms`")

    @commands.hybrid_command(name="stats", aliases=["info"])
    async def stats(self, ctx):
        """Tampilkan statistik bot."""
        uptime_sec = int(time.time() - self.start_time)
        m, s = divmod(uptime_sec, 60)
        h, m = divmod(m, 60)
        d, h = divmod(h, 24)
        uptime_str = f"{d}h {h}j {m}m {s}d"

        embed = discord.Embed(
            title="🤖 Statistik Bot Discord Music",
            color=COLOR_PRIMARY
        )
        embed.add_field(name="🌐 Total Server", value=f"`{len(self.bot.guilds)} server`", inline=True)
        embed.add_field(name="🏓 Latency Gateway", value=f"`{round(self.bot.latency * 1000)}ms`", inline=True)
        embed.add_field(name="⏱️ Uptime Bot", value=f"`{uptime_str}`", inline=True)
        embed.set_footer(text="Discord Music & Voice Bot 24/7 (Pro Edition)")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="invite")
    async def invite(self, ctx):
        """Dapatkan link invite bot publik."""
        invite_url = discord.utils.oauth_url(
            self.bot.user.id,
            permissions=discord.Permissions(permissions=36700160)
        )
        await ctx.send(f"🔗 **Link Invite Bot Publik:** [Klik di Sini untuk Mengundang Bot]({invite_url})")

    @commands.hybrid_command(name="help")
    async def help_command(self, ctx):
        """Tampilkan daftar perintah bot."""
        view = HelpPaginatorView(self.bot)
        embed = view.build_page_embed()
        await ctx.send(embed=embed, view=view)

async def setup(bot):
    await bot.add_cog(UtilityCommands(bot))
