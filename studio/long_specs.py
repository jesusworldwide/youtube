"""The 2027 plan for long videos and non-Daily-Bread Shorts, and the spec writer for it.

    .venv/bin/python long_specs.py              # write/refresh specs under production/long and production/shorts
    .venv/bin/python long_specs.py --calendar   # also rewrite content/CALENDAR-2027.md from this plan
    .venv/bin/python long_specs.py --check      # parse every script and report problems, write nothing

Scripts live in content/ (bible-stories, teachings, specials); this file only holds dates and
metadata that is not in the scripts. A spec that already has a youtube_id is never rewritten.
A spec whose script changed (before upload) is rewritten and its old render deleted.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

from daily_bread import field

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
PROD = ROOT / "production"
SONGS = ROOT / "songs " / "Unreleased"     # the folder name ends with a space
PL_STORIES, PL_TEACH, PL_DEEP, PL_PRAISE = "PLC6GBTxJGO5U", "PLf8DK5M1e4mM", "PLLiIhgd0UoXM", "PLe97inruzCn8"
BANNED = ("#nsppd", "#elroi")
DISCLOSE = ("Narration voice and visuals produced with AI tools by Jesus Worldwide. "
            "Scripture quotations are from the King James Version (public domain).")
FOOTER = ("\n\n🙏 Subscribe for Bible stories, teaching and Afro gospel worship every week:\n"
          "https://www.youtube.com/@JesusIsWorldwide?sub_confirmation=1\n"
          "📖 Daily Bread every morning: https://www.youtube.com/playlist?list=PLbjnEjWYKSSw\n"
          "🌍 https://jesusisworldwide.vercel.app\n✉️ jesusworldwide.hvn@gmail.com")

SONG = {  # released songs we hold the audio for (file, YouTube id, look)
    "Perfect Peace": ("Perfect Peace.wav", "GrIfUy1n0UY", "field"),
    "Rest in You": ("Rest in You.wav", "iURvQI_Cw_4", "night"),
    "He Will Do It": ("He Will Do It.wav", "L22Qg-HmISQ", "sunrise"),
    "New Heart, Gentle Spirit": ("New Heart, Gentle Spirit.wav", "mWVuzroEzZA", "praise"),
    "Mysteries of Praise": ("Mysteries of Praise.wav", "dQC7XfflHmM", "deep"),
    "Gates of Praise": ("Gates of Praise.wav", "FfW4qgVrpz8", "sunrise"),     # from "Gates of Praise (Original).m4a"
    "How Great You Are": ("How Great You Are.wav", "Syt7yO4KMyQ", "praise"),
}
ROTATION = list(SONG)[:5]  # fallback music for scripts that name no song we hold; fixed so adding songs doesn't reshuffle it


def song_file(name: str) -> str:
    return str(SONGS / SONG[name][0])


def iso(date: str, hhmm: str) -> str:
    return f"{date}T{hhmm}:00Z"


def add_days(date: str, n: int) -> str:
    return (dt.date.fromisoformat(date) + dt.timedelta(days=n)).isoformat()


# ---------------------------------------------------------------- the plan

def tuesdays(start: str, n: int) -> list[str]:
    return [add_days(start, 7 * i) for i in range(n)]


S1 = sorted((CONTENT / "bible-stories").glob("ep[0-9][0-9]-*.md"))
S2 = sorted((CONTENT / "bible-stories").glob("s2-ep[0-9][0-9]-*.md"))
TEACH = sorted((CONTENT / "teachings").glob("[0-9][0-9]-*.md"))
S1_ORDER = list(range(1, 13)) + list(range(13, 25))  # 25 and 26 are the Easter specials
S1_DATES = dict(zip(S1_ORDER, tuesdays("2027-01-05", 24)))
S1_DATES[25], S1_DATES[26] = ("2027-03-26", "19:00"), ("2027-03-28", "06:00")
T_DATES = dict(zip(range(1, 13), tuesdays("2027-06-22", 12)))
S2_DATES = dict(zip(range(1, 15), tuesdays("2027-09-14", 14)))
SPECIALS = {  # file stem -> (date, time)
    "2027-05-16-pentecost-the-day-the-spirit-came": ("2027-05-16", "06:00"),
    "2027-12-24-the-christmas-story": ("2027-12-24", "19:00"),
    "2027-12-31-crossover-hitherto-hath-the-lord-helped-us": ("2027-12-31", "18:00"),
}


def ep_num(p: Path) -> int:
    return int(re.search(r"ep(\d\d)", p.name).group(1))


# Soaking sets: our five songs with KJV readings between them (each set has its own readings
# and song order, so no two sets are the same video).
SOAK = [
    dict(slug="soaking-psalms-of-peace", date="2027-01-29", time="19:00", theme="field", pad=0,
         title="Soaking Worship with Scripture: Psalms of Peace",
         yt="Soaking Worship with Scripture: Psalms of Peace | Afro Gospel Prayer Music | Jesus Worldwide",
         blurb="Rest in God's peace with five Afro gospel worship songs and quiet readings from the King James Bible between them: Psalm 23, Isaiah 26, John 14, Philippians 4 and Psalm 4.",
         welcome="Welcome to this time of soaking worship. Find a quiet place, breathe slowly, and let the Word of God and these songs lead you into His peace. Between the songs we will read the Scriptures together.",
         order=["Perfect Peace", "Rest in You", "New Heart, Gentle Spirit", "He Will Do It", "Mysteries of Praise"],
         readings=[
             ("Psalm 23:1-6", "Psalm twenty-three.", [
                 "The LORD is my shepherd; I shall not want. He maketh me to lie down in green pastures: he leadeth me beside the still waters.",
                 "He restoreth my soul: he leadeth me in the paths of righteousness for his name's sake. Yea, though I walk through the valley of the shadow of death, I will fear no evil: for thou art with me; thy rod and thy staff they comfort me.",
                 "Thou preparest a table before me in the presence of mine enemies: thou anointest my head with oil; my cup runneth over. Surely goodness and mercy shall follow me all the days of my life: and I will dwell in the house of the LORD for ever."]),
             ("Isaiah 26:3-4", "Isaiah chapter twenty-six.", [
                 "Thou wilt keep him in perfect peace, whose mind is stayed on thee: because he trusteth in thee. Trust ye in the LORD for ever: for in the LORD JEHOVAH is everlasting strength:"]),
             ("John 14:27", "The words of Jesus, in John chapter fourteen.", [
                 "Peace I leave with you, my peace I give unto you: not as the world giveth, give I unto you. Let not your heart be troubled, neither let it be afraid."]),
             ("Philippians 4:6-7", "Philippians chapter four.", [
                 "Be careful for nothing; but in every thing by prayer and supplication with thanksgiving let your requests be made known unto God. And the peace of God, which passeth all understanding, shall keep your hearts and minds through Christ Jesus."]),
             ("Psalm 4:8", "Psalm four.", [
                 "I will both lay me down in peace, and sleep: for thou, LORD, only makest me dwell in safety."])],
         closing="Lord Jesus, You are the Prince of Peace. Quiet every storm in us tonight. Keep our minds stayed on You, and let Your peace guard our hearts and our homes. Amen."),
    dict(slug="soaking-lent-a-clean-heart", date="2027-02-10", time="19:00", theme="deep", pad=1,
         title="Ash Wednesday Soaking Worship: Create in Me a Clean Heart",
         yt="Ash Wednesday Worship & Scripture: Create in Me a Clean Heart | Lent 2027 | Jesus Worldwide",
         blurb="Begin Lent 2027 in quiet repentance and hope, with Afro gospel worship and readings from Psalm 51, Joel 2, Isaiah 53, Psalm 139 and 1 John 1.",
         welcome="Today is Ash Wednesday, the start of Lent, forty days of walking toward the cross and the empty tomb. Let us come to God honestly, with open hearts, and let His mercy wash over us.",
         order=["New Heart, Gentle Spirit", "Mysteries of Praise", "Rest in You", "Perfect Peace", "He Will Do It"],
         readings=[
             ("Psalm 51:1-2, 10-12", "Psalm fifty-one, the prayer of David.", [
                 "Have mercy upon me, O God, according to thy lovingkindness: according unto the multitude of thy tender mercies blot out my transgressions. Wash me throughly from mine iniquity, and cleanse me from my sin.",
                 "Create in me a clean heart, O God; and renew a right spirit within me. Cast me not away from thy presence; and take not thy holy spirit from me. Restore unto me the joy of thy salvation; and uphold me with thy free spirit."]),
             ("Joel 2:12-13", "The prophet Joel, chapter two.", [
                 "Therefore also now, saith the LORD, turn ye even to me with all your heart, and with fasting, and with weeping, and with mourning: And rend your heart, and not your garments, and turn unto the LORD your God: for he is gracious and merciful, slow to anger, and of great kindness, and repenteth him of the evil."]),
             ("Isaiah 53:4-6", "Isaiah fifty-three.", [
                 "Surely he hath borne our griefs, and carried our sorrows: yet we did esteem him stricken, smitten of God, and afflicted. But he was wounded for our transgressions, he was bruised for our iniquities: the chastisement of our peace was upon him; and with his stripes we are healed.",
                 "All we like sheep have gone astray; we have turned every one to his own way; and the LORD hath laid on him the iniquity of us all."]),
             ("Psalm 139:23-24", "Psalm one hundred and thirty-nine.", [
                 "Search me, O God, and know my heart: try me, and know my thoughts: And see if there be any wicked way in me, and lead me in the way everlasting."]),
             ("1 John 1:9", "First John, chapter one.", [
                 "If we confess our sins, he is faithful and just to forgive us our sins, and to cleanse us from all unrighteousness."])],
         closing="Father, thank You for the cross of Jesus. Search our hearts this Lent, forgive us, and make us new. Walk with us all the way to Easter morning. In Jesus' name, Amen."),
    dict(slug="soaking-psalms-of-trust", date="2027-04-30", time="19:00", theme="night", pad=2,
         title="Soaking Worship with Scripture: Psalms of Trust",
         yt="Soaking Worship with Scripture: My Help Cometh From the LORD | Afro Gospel | Jesus Worldwide",
         blurb="Lift up your eyes: Afro gospel worship with readings from Psalm 121, Proverbs 3, Psalm 46, Isaiah 41 and Romans 8, for prayer, study or rest.",
         welcome="Welcome. Whatever you are carrying tonight, you are not carrying it alone. Let these songs and these Scriptures lift your eyes to the God who keeps you.",
         order=["He Will Do It", "Perfect Peace", "Mysteries of Praise", "Rest in You", "New Heart, Gentle Spirit"],
         readings=[
             ("Psalm 121:1-8", "Psalm one hundred and twenty-one.", [
                 "I will lift up mine eyes unto the hills, from whence cometh my help. My help cometh from the LORD, which made heaven and earth.",
                 "He will not suffer thy foot to be moved: he that keepeth thee will not slumber. Behold, he that keepeth Israel shall neither slumber nor sleep. The LORD is thy keeper: the LORD is thy shade upon thy right hand.",
                 "The sun shall not smite thee by day, nor the moon by night. The LORD shall preserve thee from all evil: he shall preserve thy soul. The LORD shall preserve thy going out and thy coming in from this time forth, and even for evermore."]),
             ("Proverbs 3:5-6", "Proverbs chapter three.", [
                 "Trust in the LORD with all thine heart; and lean not unto thine own understanding. In all thy ways acknowledge him, and he shall direct thy paths."]),
             ("Psalm 46:1-2, 10", "Psalm forty-six.", [
                 "God is our refuge and strength, a very present help in trouble. Therefore will not we fear, though the earth be removed, and though the mountains be carried into the midst of the sea;",
                 "Be still, and know that I am God: I will be exalted among the heathen, I will be exalted in the earth."]),
             ("Isaiah 41:10", "Isaiah forty-one.", [
                 "Fear thou not; for I am with thee: be not dismayed; for I am thy God: I will strengthen thee; yea, I will help thee; yea, I will uphold thee with the right hand of my righteousness."]),
             ("Romans 8:38-39", "Romans chapter eight.", [
                 "For I am persuaded, that neither death, nor life, nor angels, nor principalities, nor powers, nor things present, nor things to come, Nor height, nor depth, nor any other creature, shall be able to separate us from the love of God, which is in Christ Jesus our Lord."])],
         closing="Lord, my help comes from You. I trust You with my going out and my coming in, with my family, my work and my tomorrow. Nothing can separate me from Your love. Amen."),
    dict(slug="soaking-night-worship-for-rest", date="2027-06-25", time="19:00", theme="deep", pad=3,
         title="Night Worship for Rest and Sleep",
         yt="Night Worship & Bible Verses for Sleep: He Giveth His Beloved Sleep | Jesus Worldwide",
         blurb="Calm Afro gospel worship and gentle readings from Psalm 91, Matthew 11, Psalm 3, Psalm 62 and Psalm 127 to end your day in God's presence.",
         welcome="The day is done. Lay down what you carried today, and rest in the shadow of the Almighty. Let the music play softly as you pray, or as you sleep.",
         order=["Rest in You", "Perfect Peace", "New Heart, Gentle Spirit", "Mysteries of Praise", "He Will Do It"],
         readings=[
             ("Psalm 91:1-2, 4-5", "Psalm ninety-one.", [
                 "He that dwelleth in the secret place of the most High shall abide under the shadow of the Almighty. I will say of the LORD, He is my refuge and my fortress: my God; in him will I trust.",
                 "He shall cover thee with his feathers, and under his wings shalt thou trust: his truth shall be thy shield and buckler. Thou shalt not be afraid for the terror by night; nor for the arrow that flieth by day;"]),
             ("Matthew 11:28-30", "The words of Jesus, in Matthew chapter eleven.", [
                 "Come unto me, all ye that labour and are heavy laden, and I will give you rest. Take my yoke upon you, and learn of me; for I am meek and lowly in heart: and ye shall find rest unto your souls. For my yoke is easy, and my burden is light."]),
             ("Psalm 3:5", "Psalm three.", ["I laid me down and slept; I awaked; for the LORD sustained me."]),
             ("Psalm 62:1-2", "Psalm sixty-two.", [
                 "Truly my soul waiteth upon God: from him cometh my salvation. He only is my rock and my salvation; he is my defence; I shall not be greatly moved."]),
             ("Psalm 127:2", "Psalm one hundred and twenty-seven.", [
                 "It is vain for you to rise up early, to sit up late, to eat the bread of sorrows: for so he giveth his beloved sleep."])],
         closing="Father, into Your hands I place this night. Cover me and my family with Your feathers, give me sweet sleep, and wake me in the morning to praise You again. Amen."),
    dict(slug="soaking-strength-for-the-journey", date="2027-08-27", time="19:00", theme="sunrise", pad=4,
         title="Soaking Worship with Scripture: Strength for the Journey",
         yt="Worship & Scripture for Strength: They That Wait Upon the LORD | Afro Gospel | Jesus Worldwide",
         blurb="When you are tired, wait on the LORD: Afro gospel worship with readings from Isaiah 40, Psalm 27, 2 Corinthians 12, Joshua 1 and Philippians 4.",
         welcome="Welcome. If you feel tired, weak, or worn out, this time is for you. God does not grow weary, and He gives power to the faint. Let Him renew your strength.",
         order=["Mysteries of Praise", "He Will Do It", "Rest in You", "New Heart, Gentle Spirit", "Perfect Peace"],
         readings=[
             ("Isaiah 40:28-31", "Isaiah chapter forty.", [
                 "Hast thou not known? hast thou not heard, that the everlasting God, the LORD, the Creator of the ends of the earth, fainteth not, neither is weary? there is no searching of his understanding.",
                 "He giveth power to the faint; and to them that have no might he increaseth strength. Even the youths shall faint and be weary, and the young men shall utterly fall:",
                 "But they that wait upon the LORD shall renew their strength; they shall mount up with wings as eagles; they shall run, and not be weary; and they shall walk, and not faint."]),
             ("Psalm 27:1", "Psalm twenty-seven.", [
                 "The LORD is my light and my salvation; whom shall I fear? the LORD is the strength of my life; of whom shall I be afraid?"]),
             ("2 Corinthians 12:9", "Second Corinthians, chapter twelve.", [
                 "And he said unto me, My grace is sufficient for thee: for my strength is made perfect in weakness. Most gladly therefore will I rather glory in my infirmities, that the power of Christ may rest upon me."]),
             ("Joshua 1:9", "Joshua chapter one.", [
                 "Have not I commanded thee? Be strong and of a good courage; be not afraid, neither be thou dismayed: for the LORD thy God is with thee whithersoever thou goest."]),
             ("Philippians 4:13", "Philippians chapter four.", ["I can do all things through Christ which strengtheneth me."])],
         closing="Lord, I wait on You. Where I am weak, be my strength. Lift me up on wings like eagles, and help me to run and not be weary, to walk and not faint. Amen."),
    dict(slug="soaking-fear-not", date="2027-10-29", time="19:00", theme="night", pad=0,
         title="Soaking Worship with Scripture: Fear Not, Thou Art Mine",
         yt="Worship & Scripture Against Fear: Fear Not, Thou Art Mine | Afro Gospel | Jesus Worldwide",
         blurb="Afro gospel worship with readings from Isaiah 43, Psalm 34, 2 Timothy 1, Psalm 56 and John 16, for anyone facing fear or anxiety.",
         welcome="Welcome. Fear speaks loudly, but God speaks louder. Tonight let His Word remind you who you are, and whose you are.",
         order=["Perfect Peace", "New Heart, Gentle Spirit", "He Will Do It", "Rest in You", "Mysteries of Praise"],
         readings=[
             ("Isaiah 43:1-2", "Isaiah chapter forty-three.", [
                 "But now thus saith the LORD that created thee, O Jacob, and he that formed thee, O Israel, Fear not: for I have redeemed thee, I have called thee by thy name; thou art mine.",
                 "When thou passest through the waters, I will be with thee; and through the rivers, they shall not overflow thee: when thou walkest through the fire, thou shalt not be burned; neither shall the flame kindle upon thee."]),
             ("Psalm 34:4", "Psalm thirty-four.", ["I sought the LORD, and he heard me, and delivered me from all my fears."]),
             ("2 Timothy 1:7", "Second Timothy, chapter one.", [
                 "For God hath not given us the spirit of fear; but of power, and of love, and of a sound mind."]),
             ("Psalm 56:3", "Psalm fifty-six.", ["What time I am afraid, I will trust in thee."]),
             ("John 16:33", "The words of Jesus, in John chapter sixteen.", [
                 "These things I have spoken unto you, that in me ye might have peace. In the world ye shall have tribulation: but be of good cheer; I have overcome the world."])],
         closing="Lord Jesus, You have overcome the world. I give You every fear I am holding. You have called me by name; I am Yours. Fill me with power, love and a sound mind. Amen."),
    dict(slug="soaking-advent-unto-us-a-child", date="2027-12-21", time="19:00", theme="sunrise", pad=1,
         title="Advent Worship with Scripture: Unto Us a Child Is Born",
         yt="Advent Worship & Christmas Scripture: Unto Us a Child Is Born | Jesus Worldwide",
         blurb="Prepare your heart for Christmas with Afro gospel worship and the great Advent readings: Isaiah 9, Micah 5, Mary's song in Luke 1, and John 1.",
         welcome="Christmas is almost here. Before the cooking, the travelling and the celebrations, take a quiet moment to prepare room in your heart for Jesus.",
         order=["He Will Do It", "Mysteries of Praise", "Perfect Peace", "New Heart, Gentle Spirit", "Rest in You"],
         readings=[
             ("Isaiah 9:2", "Isaiah chapter nine.", [
                 "The people that walked in darkness have seen a great light: they that dwell in the land of the shadow of death, upon them hath the light shined."]),
             ("Micah 5:2", "The prophet Micah, chapter five.", [
                 "But thou, Bethlehem Ephratah, though thou be little among the thousands of Judah, yet out of thee shall he come forth unto me that is to be ruler in Israel; whose goings forth have been from of old, from everlasting."]),
             ("Luke 1:46-49", "Luke chapter one, the song of Mary.", [
                 "And Mary said, My soul doth magnify the Lord, And my spirit hath rejoiced in God my Saviour. For he hath regarded the low estate of his handmaiden: for, behold, from henceforth all generations shall call me blessed.",
                 "For he that is mighty hath done to me great things; and holy is his name."]),
             ("Isaiah 9:6", "Isaiah chapter nine.", [
                 "For unto us a child is born, unto us a son is given: and the government shall be upon his shoulder: and his name shall be called Wonderful, Counsellor, The mighty God, The everlasting Father, The Prince of Peace."]),
             ("John 1:14", "John chapter one.", [
                 "And the Word was made flesh, and dwelt among us, (and we beheld his glory, the glory as of the only begotten of the Father,) full of grace and truth."])],
         closing="Lord Jesus, Wonderful Counsellor and Prince of Peace, come and fill our homes this Christmas. Let there be room for You in every heart. Amen."),
    dict(slug="soaking-thanksgiving-for-the-year", date="2027-12-28", time="19:00", theme="praise", pad=2,
         title="Thanksgiving Worship for the Year",
         yt="End of Year Thanksgiving Worship & Scripture 2027 | Afro Gospel | Jesus Worldwide",
         blurb="Thank God for 2027 with Afro gospel worship and readings from Psalm 100, Psalm 103, Psalm 136, Psalm 118 and James 1.",
         welcome="The year is almost over. Before we cross into a new one, let us stop and give thanks, for every answered prayer, every open door, and every day God carried us.",
         order=["Mysteries of Praise", "He Will Do It", "New Heart, Gentle Spirit", "Perfect Peace", "Rest in You"],
         readings=[
             ("Psalm 100:1-5", "Psalm one hundred.", [
                 "Make a joyful noise unto the LORD, all ye lands. Serve the LORD with gladness: come before his presence with singing. Know ye that the LORD he is God: it is he that hath made us, and not we ourselves; we are his people, and the sheep of his pasture.",
                 "Enter into his gates with thanksgiving, and into his courts with praise: be thankful unto him, and bless his name. For the LORD is good; his mercy is everlasting; and his truth endureth to all generations."]),
             ("Psalm 103:1-2", "Psalm one hundred and three.", [
                 "Bless the LORD, O my soul: and all that is within me, bless his holy name. Bless the LORD, O my soul, and forget not all his benefits:"]),
             ("Psalm 136:1-3", "Psalm one hundred and thirty-six.", [
                 "O give thanks unto the LORD; for he is good: for his mercy endureth for ever. O give thanks unto the God of gods: for his mercy endureth for ever. O give thanks to the Lord of lords: for his mercy endureth for ever."]),
             ("Psalm 118:24", "Psalm one hundred and eighteen.", ["This is the day which the LORD hath made; we will rejoice and be glad in it."]),
             ("James 1:17", "James chapter one.", [
                 "Every good gift and every perfect gift is from above, and cometh down from the Father of lights, with whom is no variableness, neither shadow of turning."])],
         closing="Father, thank You for this year. Thank You for every good and perfect gift, for the people You gave us, and for carrying us through what we could not carry. We bless Your holy name. Amen."),
]

# Song-clip Shorts: 1st and 3rd Friday of each month, 17:00 GMT. (song, hook, verse, ref, where in the song 0..1)
SONG_CLIPS = [
    ("Perfect Peace", "When your mind won't stop racing", "Thou wilt keep him in perfect peace, whose mind is stayed on thee: because he trusteth in thee.", "Isaiah 26:3", .30),
    ("He Will Do It", "What God started, He finishes", "Being confident of this very thing, that he which hath begun a good work in you will perform it until the day of Jesus Christ:", "Philippians 1:6", .35),
    ("Rest in You", "Tired? Come and rest", "Come unto me, all ye that labour and are heavy laden, and I will give you rest.", "Matthew 11:28", .30),
    ("New Heart, Gentle Spirit", "God gives new hearts", "A new heart also will I give you, and a new spirit will I put within you.", "Ezekiel 36:26", .30),
    ("Mysteries of Praise", "Praise with your whole heart", "I will sing with the spirit, and I will sing with the understanding also.", "1 Corinthians 14:15", .35),
    ("Perfect Peace", "Peace the world can't give", "Peace I leave with you, my peace I give unto you: not as the world giveth, give I unto you.", "John 14:27", .55),
    ("He Will Do It", "He is faithful. He will do it", "Faithful is he that calleth you, who also will do it.", "1 Thessalonians 5:24", .55),
    ("Rest in You", "His presence goes with you", "My presence shall go with thee, and I will give thee rest.", "Exodus 33:14", .55),
    ("New Heart, Gentle Spirit", "Old things are passed away", "Therefore if any man be in Christ, he is a new creature: old things are passed away; behold, all things are become new.", "2 Corinthians 5:17", .55),
    ("Mysteries of Praise", "Everything that breathes, praise Him", "Let every thing that hath breath praise the LORD. Praise ye the LORD.", "Psalm 150:6", .55),
    ("Perfect Peace", "Strength and peace for you", "The LORD will give strength unto his people; the LORD will bless his people with peace.", "Psalm 29:11", .70),
    ("He Will Do It", "Hold on. He promised", "Let us hold fast the profession of our faith without wavering; (for he is faithful that promised;)", "Hebrews 10:23", .70),
    ("Rest in You", "Return to your rest, my soul", "Return unto thy rest, O my soul; for the LORD hath dealt bountifully with thee.", "Psalm 116:7", .70),
    ("New Heart, Gentle Spirit", "Create in me a clean heart", "Create in me a clean heart, O God; and renew a right spirit within me.", "Psalm 51:10", .70),
    ("Mysteries of Praise", "Praise that never stops", "I will bless the LORD at all times: his praise shall continually be in my mouth.", "Psalm 34:1", .70),
    ("Perfect Peace", "Peace that passes understanding", "And the peace of God, which passeth all understanding, shall keep your hearts and minds through Christ Jesus.", "Philippians 4:7", .42),
    ("He Will Do It", "He will perfect it", "The LORD will perfect that which concerneth me: thy mercy, O LORD, endureth for ever:", "Psalm 138:8", .42),
    ("Rest in You", "My soul waits for God", "Truly my soul waiteth upon God: from him cometh my salvation.", "Psalm 62:1", .42),
    ("New Heart, Gentle Spirit", "The fruit of the Spirit", "But the fruit of the Spirit is love, joy, peace, longsuffering, gentleness, goodness, faith,", "Galatians 5:22", .42),
    ("Mysteries of Praise", "God lives in our praise", "But thou art holy, O thou that inhabitest the praises of Israel.", "Psalm 22:3", .42),
    ("Perfect Peace", "Be still", "Be still, and know that I am God:", "Psalm 46:10", .82),
    ("He Will Do It", "Nothing is too hard for Him", "Ah Lord GOD! behold, thou hast made the heaven and the earth by thy great power and stretched out arm, and there is nothing too hard for thee:", "Jeremiah 32:17", .82),
    ("Rest in You", "Green pastures, still waters", "He maketh me to lie down in green pastures: he leadeth me beside the still waters.", "Psalm 23:2", .82),
    ("Mysteries of Praise", "Christ in you, the hope of glory", "Christ in you, the hope of glory:", "Colossians 1:27", .82),
]


def clip_dates() -> list[str]:
    out = []
    for m in range(1, 13):
        fridays = [d for d in (dt.date(2027, m, k) for k in range(1, 29)) if d.weekday() == 4]
        out += [fridays[0].isoformat(), fridays[2].isoformat()]
    return out


# ---------------------------------------------------------------- script parsing

def hfield(head: str, name: str) -> str:
    """Header line like **Passage:** ... (with or without a leading '- ')."""
    m = re.search(rf"^(?:- )?\*\*{re.escape(name)}[^*]*:\*\*\s*(.+)$", head, re.M)
    return m.group(1).strip() if m else ""


def clean_speech(t: str) -> str:
    t = re.sub(r"\*\([^)]*\)\*", "", t)            # *(pause)* style notes
    t = re.sub(r"\*\[[^\]]*\]\*", "", t)            # *[stage directions]*
    t = t.replace("**", "").replace("*", "").replace("_", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def code_block(md: str, heading: str) -> str:
    m = re.search(rf"^###\s+{heading}[^\n]*\n+```[a-z]*\n(.*?)\n```", md, re.S | re.M | re.I)
    return m.group(1).strip() if m else ""


def plain_block(md: str, heading: str) -> str:
    m = re.search(rf"^###\s+{heading}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", md, re.S | re.M | re.I)
    return m.group(1).strip() if m else ""


def parse_story(md: str) -> dict:
    head = md.split("\n## ", 1)[0]
    title = re.sub(r"^#\s*", "", head.splitlines()[0]).split("·")[-1].strip()
    segs = []
    for m in re.finditer(r"^## Beat \d+\s*·\s*(.+?)(?:\s*\((\d+:\d\d)\))?\s*$\n(.*?)(?=^## |\Z)", md, re.S | re.M):
        name, body = m.group(1).strip(), m.group(3)
        if re.match(r"(?i)cold open", name):     # production labels aren't for viewers
            name = title
        elif re.match(r"(?i)welcome", name):
            name = "Akwaaba! Welcome"
        elif re.match(r"(?i)(call to action|next time|next week)", name):
            name = "Next time"
        speech = clean_speech(" ".join(l[1:].strip() for l in body.splitlines() if l.startswith(">")))
        cards = [{"text": q.strip(), "ref": f"{r.strip()} (KJV)"}
                 for q, r in re.findall(r'\*\*[“"](.+?)[”"]\s*·\s*(.+?)\s*\(KJV\)\*\*', body)]
        if not speech:
            intro = len(segs) < 3
            segs.append({"title": "Title" if intro else "Next episode", "music": "intro" if intro else "outro"})
        else:
            segs.append({"title": name, "text": speech, "cards": cards})
    meta = md.split("## YouTube metadata", 1)[-1] if "## YouTube metadata" in md else md
    tags = [t.strip() for t in re.split(r",|\n", code_block(meta, "Tags")) if t.strip()]
    return {"title": title, "segments": segs, "yt_title": code_block(meta, "Title"),
            "description": code_block(meta, "Description"), "tags": tags,
            "passage": hfield(head, "Passage"), "music_line": hfield(head, "Intro / outro music")}


def parse_teaching(md: str) -> dict:
    head = md.split("## SCRIPT", 1)[0]
    title = re.sub(r"^#\s*", "", head.splitlines()[0])
    title = title.split(":", 1)[-1].strip() if ":" in title else title
    script = md.split("## SCRIPT", 1)[1].split("## YOUTUBE METADATA", 1)[0]
    segs = []
    for m in re.finditer(r"^### \d+\.\s*(.+?)(?:\s*\((\d+:\d\d)[^)]*\))?\s*$\n(.*?)(?=^### |\Z)", script, re.S | re.M):
        name, body = m.group(1).strip(), m.group(3)
        speech, cards = [], []
        for para in re.split(r"\n\s*\n", body):
            lines = [l for l in para.strip().splitlines() if l.strip()]
            if not lines or lines[0].strip().startswith("*["):
                continue
            if all(l.startswith(">") for l in lines):
                q = [l[1:].strip() for l in lines]
                ref = ""
                if q and re.match(r"^\((.+)\)$", q[-1]):
                    ref = re.match(r"^\((.+)\)$", q[-1]).group(1)
                    q = q[:-1]
                q = [x.strip('"“”') for x in q if x.strip()]
                r = re.sub(r",?\s*KJV$", "", ref).replace(" to ", "–") + " (KJV)" if ref else ""
                cards += [{"text": x, "ref": r} for x in q]  # each passage keeps its own reference
                speech.append(" ".join(q))
                continue
            p = re.sub(r"^\*\*Application\.\*\*\s*", "", " ".join(lines))
            speech.append(p)
        if re.match(r"(?i)hook", name):
            name = title
        elif re.match(r"(?i)welcome", name):
            name = "Welcome to The Worship Life"
        elif re.match(r"(?i)call to action", name):
            name = "This week, and our song"
        segs.append({"title": re.sub(r"^Point (\d):", r"Point \1 ·", name), "text": clean_speech(" ".join(speech)), "cards": cards})
    meta = md.split("## YOUTUBE METADATA", 1)[-1]
    yt_title = plain_block(meta, "Title").splitlines()[0].strip() if plain_block(meta, "Title") else ""
    tags = [re.sub(r"^\d+\.\s*", "", l).strip() for l in plain_block(meta, r"Tags").splitlines() if re.match(r"^\d+\.", l.strip())]
    return {"title": title, "segments": segs, "yt_title": yt_title, "description": plain_block(meta, "Description"),
            "tags": tags, "passage": hfield(head, "Passage"), "music_line": hfield(head, "Linked song")}


def parse_short(md: str) -> dict | None:
    if "\n## Short" not in md:
        return None
    block = md.split("\n## Short", 1)[1]
    vm = re.match(r'"(.+)"\s*\((.+?),\s*KJV\)', field(block, "Verse"))
    beats_m = re.search(r"- \*\*On-screen text beats:\*\*\s*\n((?:\s+- .+\n?)+)", block)
    desc_m = re.search(r"- \*\*Description:\*\*\s*(.+?)(?=\n## |\n---|\Z)", block, re.S)
    return {"title": field(block, "Title"), "hook": field(block, "On-screen hook"), "script": field(block, "Script"),
            "verse": {"text": vm.group(1), "ref": f"{vm.group(2)} (KJV)"} if vm else None,
            "beats": [b.strip()[2:].strip() for b in beats_m.group(1).strip().splitlines()] if beats_m else [],
            "description": desc_m.group(1).strip() if desc_m else ""}


# ---------------------------------------------------------------- spec builders

def fix_desc(desc: str) -> str:
    desc = re.sub(r"(?m)^\[If applicable:\].*$", DISCLOSE, desc)
    desc = re.sub(r"(?m)^Scripture quotations (are )?from the King James Version \(public domain\)\.\s*$", DISCLOSE, desc)
    if DISCLOSE not in desc:
        desc = desc.rstrip() + "\n\n" + DISCLOSE
    first = desc.find(DISCLOSE)
    desc = desc[:first + len(DISCLOSE)] + desc[first + len(DISCLOSE):].replace("\n" + DISCLOSE, "")
    desc = re.sub(r"\n{3,}", "\n\n", desc)
    for b in BANNED:
        desc = re.sub(re.escape(b) + r"\b", "", desc, flags=re.I)
    return desc


def fit_tags(tags: list[str]) -> list[str]:
    out, n = [], 0
    for t in dict.fromkeys(t.strip() for t in tags if t.strip()):
        cost = len(t) + (2 if " " in t else 0) + 1
        if n + cost > 450:   # YouTube rejects more than 500 characters of tags
            break
        out.append(t)
        n += cost
    return out


def songs_in(line: str) -> list[str]:
    return [song_file(n) for n in SONG if n.lower().replace(",", "") in line.lower().replace(",", "")]


def narrated_spec(src: Path, kind: str, kicker: str, date: str, hhmm: str, playlist: str, theme: str,
                  offset: int, next_line: str) -> tuple[dict, dict | None]:
    md = src.read_text()
    d = parse_teaching(md) if kind == "teaching" else parse_story(md)
    if kind == "teaching":  # music only at the very start and end, never under speech
        d["segments"] = [{"title": d["segments"][0]["title"], "music": "intro", "seconds": 8}] + d["segments"] + \
                        [{"title": "Subscribe", "music": "outro", "seconds": 18}]
    music = songs_in(d["music_line"]) or [song_file(ROTATION[offset % len(ROTATION)])]
    used = next(n for n in SONG if song_file(n) == music[0])
    desc = re.sub(r"(?m)^🎧.*\n?", "", d["description"])            # no podcast feed exists yet
    desc = re.sub(r"(?m)^.*\[link\].*\n?", "", desc)
    desc = re.sub(r"(?m)^🎵 Music:.*$", f'🎵 Music: "{used}" by Jesus Worldwide: https://youtu.be/{SONG[used][1]}', desc)
    d["description"] = desc
    spec = {
        "kind": "narrated", "series": kind, "title": d["title"], "kicker": kicker, "passage": d["passage"],
        "theme": theme, "music": music, "music_offset": offset,
        "bed": None if kind == "teaching" else "song", "next": next_line, "segments": d["segments"],
        "thumb_kicker": kicker, "output": "video.mp4",
        "source": str(src.relative_to(ROOT)), "source_hash": hashlib.sha1(md.encode()).hexdigest()[:12],
        "youtube": {"title": d["yt_title"][:100], "description": fix_desc(d["description"])[:4900] + "",
                    "tags": fit_tags(d["tags"] + ["Jesus Worldwide"]), "category_id": "27",
                    "publish_at": iso(date, hhmm), "playlist_id": playlist},
    }
    sh = parse_short(md)
    short = None
    if sh and sh["verse"]:
        sdate = add_days(date, 2)
        short = {
            "kind": "daily-bread", "date": sdate, "format": "Companion Short", "theme": kicker,
            "voice": "en-US-AndrewNeural", "rate": "-6%", "hook": sh["hook"], "verse": sh["verse"],
            "script": sh["script"], "beats": sh["beats"], "label": kicker,
            "cta_html": "Full episode<br>on our channel ▶️" if kind != "teaching" else "Full teaching<br>on our channel ▶️",
            "output": "video.mp4", "source": spec["source"], "source_hash": spec["source_hash"],
            "youtube": {"title": sh["title"][:100],
                        "description": fix_desc(sh["description"] + "\n\nWatch the full video on our channel: "
                                                "https://www.youtube.com/@JesusIsWorldwide/videos").replace(DISCLOSE, "")
                        + "\n\nScripture: King James Version (public domain). Voice and visuals produced with AI tools by Jesus Worldwide.",
                        "tags": fit_tags(["Jesus Worldwide", "Bible story" if kind != "teaching" else "Bible teaching", "Christian shorts"]
                                         + re.findall(r"#(\w+)", sh["description"])),
                        "category_id": "27", "publish_at": iso(sdate, "15:00")},
        }
    return spec, short


def soak_spec(s: dict) -> dict:
    segs = [{"title": "Welcome", "text": s["welcome"], "cards": []}]
    for (ref, intro, parts), song in zip(s["readings"], s["order"]):
        segs.append({"title": ref, "text": intro + " " + " ".join(parts),
                     "cards": [{"text": p, "ref": f"{ref} (KJV)"} for p in parts]})
        f, _, th = SONG[song]
        segs.append({"title": song, "song": {"file": song_file(song), "title": song, "theme": th,
                                             "verse": parts[0].split(":")[0].split(";")[0][:120] if len(parts[0]) > 140 else parts[0],
                                             "ref": f"{ref} (KJV)"}})
    segs.append({"title": "Closing prayer", "text": "Let us pray. " + s["closing"], "cards": []})
    songs = "\n".join(f"• {n}: https://youtu.be/{SONG[n][1]}" for n in s["order"])
    desc = (f"{s['blurb']} 🕊️\n\nNo ads breaks in the music from us, just worship and the Word. Perfect for prayer, Bible study, work or rest.\n\n"
            f"⏱️ Chapters\n{{CHAPTERS}}\n\n🎵 Songs\n{songs}\n\n💬 Drop your prayer request in the comments; we pray over every one."
            + FOOTER + "\n\n" + DISCLOSE + " Music by Jesus Worldwide.\n\n#SoakingWorship #JesusWorldwide #AfroGospel #PrayerMusic #WorshipSongs")
    return {"kind": "narrated", "series": "soaking", "title": s["title"], "kicker": "Soaking Worship · Scripture",
            "thumb_title": s["title"].split(":")[-1].strip(), "thumb_kicker": "Soaking Worship with Scripture",
            "passage": "", "theme": s["theme"], "music": [], "music_offset": s["pad"], "bed": "pad", "segments": segs,
            "output": "video.mp4", "source": "studio/long_specs.py", "source_hash": hashlib.sha1(json.dumps(s).encode()).hexdigest()[:12],
            "youtube": {"title": s["yt"][:100], "description": desc.replace("No ads breaks", "No breaks"),
                        "tags": fit_tags(["soaking worship", "worship with scripture", "prayer music", "Bible verses",
                                          "Afro gospel", "Jesus Worldwide", "KJV scripture", "quiet time music", "Christian worship",
                                          "Ghana gospel music", "deep worship"]),
                        "category_id": "10", "publish_at": iso(s["date"], s["time"]), "playlist_id": PL_DEEP}}


def clip_spec(date: str, clip: tuple) -> dict:
    song, hook, verse, ref, at = clip
    f, vid, th = SONG[song]
    import wave
    try:
        with wave.open(song_file(song)) as w:
            length = w.getnframes() / w.getframerate()
    except Exception:
        length = 200.0
    tag = re.sub(r"\W", "", song.title())
    return {"kind": "song-short", "date": date, "song": {"file": song_file(song), "title": song, "theme": th},
            "start": round(min(length * at, length - 45), 1), "seconds": 40, "hook": hook, "verse": verse,
            "ref": f"{ref} (KJV)", "output": "video.mp4", "source": "studio/long_specs.py",
            "youtube": {"title": f"{hook} 🎶 {song} #shorts #AfroGospel"[:100],
                        "description": (f"\"{verse}\" ({ref}, KJV)\n\nA moment from \"{song}\" by Jesus Worldwide.\n"
                                        f"Full song: https://youtu.be/{vid}\n\n#JesusWorldwide #AfroGospel #{tag} #WorshipSongs"
                                        "\n\nMusic produced with AI tools by Jesus Worldwide. Scripture: King James Version (public domain)."),
                        "tags": fit_tags([song, f"{song} Jesus Worldwide", "Jesus Worldwide", "afro gospel", "worship songs",
                                          "gospel shorts", "Christian music", "Ghana gospel music", ref]),
                        "category_id": "10", "publish_at": iso(date, "17:00"),
                        "playlist_id": PL_DEEP if th in ("night", "deep", "field") else PL_PRAISE}}


# ---------------------------------------------------------------- the whole year

def plan() -> list[tuple[str, str, Path | None, dict]]:
    """[(folder, slug, script or None, spec)], long videos and their Shorts, plus song clips."""
    items = []
    s1 = {ep_num(p): p for p in S1}
    s2 = {ep_num(p): p for p in S2}
    te = {int(p.name[:2]): p for p in TEACH}
    order = sorted(S1_DATES, key=lambda e: S1_DATES[e] if isinstance(S1_DATES[e], str) else S1_DATES[e][0])
    themes = ["sunrise", "field", "night", "praise", "deep"]

    def nxt(seq: list[tuple[str, str]], i: int, fallback: str) -> str:
        return f"Next: {seq[i + 1][1]} · {seq[i + 1][0]}" if i + 1 < len(seq) else fallback

    def dlabel(d: str) -> str:
        x = dt.date.fromisoformat(d)
        return f"{x:%a} {x.day} {x:%b}"

    long_cal = []
    for e in order:
        when = S1_DATES[e]
        date, hhmm = (when, "19:00") if isinstance(when, str) else when
        long_cal.append(("s1", e, date, hhmm))
    for e, d in T_DATES.items():
        long_cal.append(("teaching", e, d, "19:00"))
    for e, d in S2_DATES.items():
        long_cal.append(("s2", e, d, "19:00"))
    for stem, (d, hhmm) in SPECIALS.items():
        long_cal.append(("special", stem, d, hhmm))
    long_cal.sort(key=lambda x: (x[2], x[3]))
    titles = []
    for series, e, d, _ in long_cal:
        src = {"s1": s1, "s2": s2, "teaching": te}.get(series, {}).get(e) if series != "special" else CONTENT / "specials" / f"{e}.md"
        name = (re.sub(r"^#\s*", "", src.read_text().splitlines()[0]).split("·")[-1].split(":")[-1].strip()
                if src and src.exists() else str(e))
        titles.append((dlabel(d), name))
    for i, (series, e, date, hhmm) in enumerate(long_cal):
        nl = nxt(titles, i, "New Bible stories every Tuesday")
        if series == "special":
            src = CONTENT / "specials" / f"{e}.md"
            kicker = "Bible Story Special" if "pentecost" in e else "Christmas Special" if "christmas" in e else "Watch Night Special"
            slug, pl, kind = e[11:], PL_STORIES if "pentecost" in e else PL_DEEP, "story"
        elif series == "teaching":
            src, kicker, kind = te.get(e), f"The Worship Life · Episode {e}", "teaching"
            slug, pl = f"worship-life-{e:02d}", PL_TEACH
        else:
            src = (s1 if series == "s1" else s2).get(e)
            kicker = f"Bible Stories · Episode {e}" if series == "s1" else f"Bible Stories · Season 2 · Episode {e}"
            slug = f"{'bible-stories' if series == 's1' else 'bible-stories-s2'}-{e:02d}"
            pl, kind = PL_STORIES, "story"
        if not src or not src.exists():
            items.append(("long", slug, None, {"missing": True, "publish_at": iso(date, hhmm), "kicker": kicker}))
            continue
        spec, short = narrated_spec(src, kind, kicker, date, hhmm, pl, themes[i % 5], i, nl)
        items.append(("long", f"{date}-{slug}", src, spec))
        if short:
            if "crossover" in slug:  # publish the teaser before the night, not in 2028
                short["date"] = "2027-12-30"
                short["youtube"]["publish_at"] = iso("2027-12-30", "15:00")
            items.append(("shorts", f"{short['date']}-{slug}", src, short))
    for s in SOAK:
        items.append(("long", f"{s['date']}-{s['slug']}", None, soak_spec(s)))
    for date, clip in zip(clip_dates(), SONG_CLIPS):
        items.append(("shorts", f"{date}-song-{re.sub(r'[^a-z]+', '-', clip[0].lower()).strip('-')}", None, clip_spec(date, clip)))
    return items


def check(spec: dict) -> list[str]:
    probs = []
    if spec.get("missing"):
        return ["script not written yet"]
    yt = spec["youtube"]
    if not yt.get("title"):
        probs.append("no YouTube title")
    if len(yt["title"]) > 100:
        probs.append("title over 100 chars")
    if any(b in (yt["description"] + yt["title"]).lower() for b in BANNED):
        probs.append("banned hashtag")
    if spec["kind"] == "narrated":
        words = sum(len(s.get("text", "").split()) for s in spec["segments"])
        if spec.get("series") in ("story", "teaching") and "{CHAPTERS}" not in yt["description"]:
            probs.append("description has no {CHAPTERS}")
        if spec.get("series") == "story" and not (900 <= words <= 2000):
            probs.append(f"{words} spoken words")
        if spec.get("series") == "teaching" and not (1500 <= words <= 3000):
            probs.append(f"{words} spoken words")
        if not any(s.get("music") for s in spec["segments"]) and spec.get("series") != "soaking":
            probs.append("no intro/outro music beat")
    if spec["kind"] == "daily-bread" and spec["verse"] and spec["verse"]["text"][:30].lower() not in spec["script"].lower():
        probs.append("Short script doesn't read its verse")
    return probs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--calendar", action="store_true")
    a = ap.parse_args()
    items = plan()
    for folder, slug, src, spec in items:
        probs = check(spec)
        pub = spec.get("publish_at") or spec["youtube"]["publish_at"]
        if spec.get("series") == "story" or spec.get("series") == "teaching":
            words = sum(len(s.get("text", "").split()) for s in spec["segments"])
            info = f"{words}w"
        else:
            info = ""
        print(f"{pub[:16]}  {folder:6s} {slug:62s} {info:6s} {'; '.join(probs) or 'ok'}")
        if a.check or spec.get("missing"):
            continue
        d = PROD / folder / slug
        f = d / "spec.json"
        if f.exists():
            old = json.loads(f.read_text())
            if old.get("youtube_id"):
                continue
            if old.get("source_hash") == spec.get("source_hash") and old["youtube"]["publish_at"] == spec["youtube"]["publish_at"] \
                    and old.get("music") == spec.get("music") and (d / "video.mp4").exists():
                continue  # unchanged and already rendered: keep its filled-in chapters
            (d / "video.mp4").unlink(missing_ok=True)
        d.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    if a.calendar:
        write_calendar(items)


def write_calendar(items) -> None:
    """content/CALENDAR-2027.md: the dated plan, generated from this file."""
    rows = []
    for folder, slug, src, spec in items:
        if spec.get("missing"):
            rows.append((spec["publish_at"], "Long", spec["kicker"], "script missing", ""))
            continue
        yt = spec["youtube"]
        kind = ("Long" if folder == "long" else "Short")
        what = (spec.get("kicker") or spec.get("label") or "") if spec["kind"] != "song-short" else f"Song clip · {spec['song']['title']}"
        name = spec.get("title") or yt["title"].split(" #")[0]
        if spec["kind"] == "daily-bread":
            name = yt["title"].split(" #")[0]
        rows.append((yt["publish_at"], kind, what, name, str(src.relative_to(ROOT)) if src else "studio/long_specs.py"))
    rows.sort()
    out = ["# Jesus Worldwide: 2027 video calendar", "",
           "Generated by `studio/long_specs.py --calendar` (edit dates there, scripts in `content/`). All times GMT.",
           "Every item has a spec under `production/long/` or `production/shorts/`; the daily queue renders and uploads",
           "them as private videos that YouTube makes public at the time below.", "",
           "## Weekly rhythm", "",
           "| Slot | What | Where it comes from |", "|---|---|---|",
           "| Every day 06:00 | **Daily Bread** Short (365 in 2027) | `content/daily-bread/2027-*.md` → `production/daily-bread/` |",
           "| Tuesday 19:00 | **Long video**: Under the Mango Tree S1 (5 Jan–15 Jun), The Worship Life (22 Jun–7 Sep), Under the Mango Tree S2 on Acts (14 Sep–14 Dec) | `content/bible-stories/`, `content/teachings/` |",
           "| Thursday 15:00 | **Companion Short** cut from that week's long video (same voice, its own script) | `## Short` block at the end of each script |",
           "| 1st & 3rd Friday 17:00 | **Song clip Short** from a released song, with a KJV verse | `SONG_CLIPS` in `studio/long_specs.py` |",
           "| About every 2 months, Friday 19:00 | **Soaking worship with Scripture**: our five songs with KJV readings between them, a different set each time | `SOAK` in `studio/long_specs.py` |",
           "| Seasons | Lent (Ash Wednesday 10 Feb), Good Friday 26 Mar + Easter Sunday 28 Mar (S1 ep25–26), Pentecost 16 May, Advent 21 Dec, Christmas Eve 24 Dec, year-end 28 Dec, Watch Night 31 Dec | `content/specials/`, `content/bible-stories/` |",
           "", f"Totals beyond Daily Bread: {sum(1 for r in rows if r[1] == 'Long')} long videos and {sum(1 for r in rows if r[1] == 'Short')} Shorts.", ""]
    month = ""
    for pub, kind, what, name, src in rows:
        d = dt.datetime.fromisoformat(pub.replace("Z", ""))
        if d.strftime("%B") != month:
            month = d.strftime("%B")
            out += ["", f"## {month} 2027", "", "| Date | Time | Type | Series | Title | Script |", "|---|---|---|---|---|---|"]
        out.append(f"| {d:%a} {d.day} {d:%b} | {d:%H:%M} | {kind} | {what} | {name} | {src} |")
    out += ["", "## Waiting on the owner", "",
            "- **New songs** (`content/music/NEW-SONGS-Q1-2027.md`): *Born for the Nations*, *You Crowned My Year*, *Meda Wo Ase* and",
            "  *Here I Lay It Down* have lyrics and style prompts but no audio yet. When the audio arrives in `songs /Unreleased/`,",
            "  add them to `RELEASES` in `studio/music_specs.py` on a free Friday 19:00 slot (suggested: Meda Wo Ase 22 Jan, Here I Lay",
            "  It Down 5 Mar, Born for the Nations 10 Dec, You Crowned My Year 17 Dec) and to `SONG`/`SONG_CLIPS` here for clips.",
            "- **Altered content:** the setting isn't offered in this channel's Studio, so skip it. Every description already says the narration and visuals are made with AI.", ""]
    (CONTENT / "CALENDAR-2027.md").write_text("\n".join(out))
    print(f"wrote content/CALENDAR-2027.md ({len(rows)} items)")


if __name__ == "__main__":
    main()
