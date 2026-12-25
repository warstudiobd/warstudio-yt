# Warstudio YT Web

আলাদা Next.js (App Router) + TypeScript + Tailwind CSS ওয়েবসাইট ও ড্যাশবোর্ড। এটি `run_daily.py` বা `.github/workflows/*` ব্যবহার/পরিবর্তন করে না; Supabase থেকে `public.videos` পড়ে এবং GitHub Actions-এর সর্বশেষ run দেখায়।

## স্থানীয়ভাবে চালানো

আগে Node.js 22+ ব্যবহার করুন।

```bash
cd web
npm install
cp .env.example .env.local
# .env.local-এ আপনার Supabase public env দুটি বসান
npm run dev
```

`.env.local` কমিট করবেন না। `NEXT_PUBLIC_*` মান ব্রাউজারে যায়, তাই এখানে শুধু Supabase URL ও **anon public key** রাখুন।

## Supabase সেটআপ

1. Supabase প্রজেক্টের **SQL Editor** খুলুন।
2. [`supabase/videos.sql`](supabase/videos.sql) এবং (Team ট্যাবের জন্য) [`supabase/team_members.sql`](supabase/team_members.sql)-এর সম্পূর্ণ SQL চালান।
3. **Project Settings → API** থেকে Project URL ও `anon` public key নিন।
4. `.env.local`-এ দিন:

```dotenv
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-public-key
```

SQL ফাইলটি `videos` টেবিল, `(episode_number desc, created_at desc)` ইনডেক্স এবং RLS তৈরি করে। RLS policy শুধু `SELECT` (`anon` ও `authenticated`)-এর জন্য খোলা; `INSERT`, `UPDATE`, `DELETE` public নয়। Service-role key কখনো `NEXT_PUBLIC_` দিয়ে শুরু করবেন না বা ক্লায়েন্ট কোডে রাখবেন না।

## GitHub Actions status

`/api/workflow` সার্ভার রুটটি public GitHub API থেকে `render.yml`-এর সর্বশেষ run পড়ে। ডিফল্ট repository `warstudiobd/warstudio-yt`; প্রয়োজনে `.env.local`-এ `GITHUB_REPOSITORY=owner/repo` দিন। প্রাইভেট রিপোজিটরির জন্য শুধু সার্ভারে `GITHUB_TOKEN` সেট করুন—এটি Vercel Environment Variables-এ রাখুন, কোডে বা ব্রাউজারে নয়। Token না থাকলে public repo-র status কাজ করবে; API rate limit/নেটওয়ার্ক ব্যর্থ হলে ড্যাশবোর্ড আলাদা fallback দেখাবে।

ডিফল্ট cron summary বিদ্যমান workflow অনুযায়ী **প্রতিদিন 00:00 UTC** (`0 0 * * *`)।

### ম্যানুয়ালি চালানো ও আপলোড

`render.yml`-এ **Run workflow** চাপলে তিনটি ইনপুট আসে:

| ইনপুট | ডিফল্ট | কাজ |
|---|---|---|
| `category` | `horror` | `horror` বা `kids_sheru` — কোন চ্যানেলের গল্প বানাবে |
| `enable_uploads` | `false` | `true` দিলে Facebook-এ আপলোড হয় (`FB_PAGE_TOKEN` লাগে) |
| `upload_youtube` | `false` | `true` দিলে YouTube-এ আপলোড হয় (`YT_TOKEN_JSON` লাগে) |

**গুরুত্বপূর্ণ:** GitHub Actions রানারে কোনো ক্রেডেনশিয়াল থাকে না, তাই ডিফল্টে কোনো আপলোড হয় না — শুধু ভিডিও রেন্ডার হয়ে `rendered-media-<category>` artifact-এ যায় (১ দিন পর মুছে যায়)। সত্যিকারের আপলোড চালু করতে রিপোতে এই secrets যোগ করুন:

| Secret | কী |
|---|---|
| `GEMINI_API_KEY` | স্ক্রিপ্ট জেনারেশন (আগে থেকেই লাগে) |
| `YT_TOKEN_JSON` | `token.json`-এর পুরো কন্টেন্ট (YouTube OAuth) |
| `FB_PAGE_TOKEN` | Facebook Page access token |
| `FB_PAGE_ID` | (ঐচ্ছিক) Page ID; না দিলে `1534005119794717` |
| `AGNES_API_KEY` | (ঐচ্ছিক) Agnes AI-র ফ্রি key — সত্যিকারের AI ক্লিপ বানাতে |

### ভিজ্যুয়াল (কার্টুন/অ্যানিমেশন)

পুরোনো `assets/` ফোল্ডার (মোবাইলের স্টোরেজ থেকে নেওয়া ছবি) বাদ দেওয়া হয়েছে — সেটি স্থির/কালো ভিডিও বানাচ্ছিল। এখন [`visuals.py`](../visuals.py) **ক্যাটাগরি-অনুযায়ী অ্যানিমেটেড ব্যাকগ্রাউন্ড** বানায়:

- `horror` → গভীর বেগুনি/নীল ধোঁয়া, ধীরে নাড়া লাল আলো, vignette — **কালো নয়, দৃশ্যমান**
- `kids_sheru` → উজ্জ্বল আকাশি-হলুদ, নাড়া রঙিন আকার — প্লেহফুল

`AGNES_API_KEY` সেট থাকলে প্রথমে Agnes AI দিয়ে সত্যিকারের AI ক্লিপ চেষ্টা করা হয়; ব্যর্থ হলে বা key না থাকলে procedural অ্যানিমেশন ব্যবহার হয় — তাই ভিডিও কখনো কালো আসে না।

টুল রিপোগুলো [`fallbacks/`](../fallbacks/)-এ submodule হিসেবে আছে ([`.gitmodules`](../.gitmodules)):

| Submodule | কাজ |
|---|---|
| `lcy362/agnes-video-generator` | ফ্রি AI ভিডিও জেনারেটর (text/image → ৪–১২s 720p) |
| `naqashafzal/AI-Content-Studio` | সম্পূর্ণ অটোমেশন স্টুডিও |
| `lcy362/vimax-agnes` | Agnes API-এর agentic পাইপলাইন |
| `lcy362/free-short-video-studio` | ব্রাউজার-ভিত্তিক শর্ট ভিডিও স্টুডিও |

> NSFW/18+ রিপোগুলো (যেমন `Anime-AI-Image-Video-Generator`, `AI-For-NSFWGeneration`) ইচ্ছাকৃতভাবে যোগ করা হয়নি — আপনার চ্যানেল পারিবারিক ও horror, সেগুলো চ্যানেল ব্যান হতে পারে।

`cron_wrapper.sh` (Termux) আলাদাভাবে `~/meta_env.sh` ও `~/warstudio_yt/token.json` ব্যবহার করে — ফোনে চালালে CI secret ছাড়াই আপলোড হয়।

### কন্টেন্ট ফরম্যাট (রেফারেন্স ভিডিও থেকে)

প্রতিটি ক্যাটাগরির কাঠামো [`prompts/<category>.json`](../prompts/)-এ `structure_template` হিসেবে লেখা। কাঠামোগুলো রেফারেন্স ভিডিওর ট্রান্সক্রিপ্ট বিশ্লেষণ করে বের করা:

**`horror` → ১০–২০ মিনিট** ([`prompts/horror.json`](../prompts/horror.json), ১৭ ধাপ)
প্রটাগোনিস্ট পরিচয় → বাধ্যতামূলক যাত্রা → **৪টি সতর্কতা** (নিজের মানুষ, রাস্তার পথিক, মালিক, সঙ্গীর লিজেন্ড) → প্রতারণা → সিদ্ধান্ত → **৩ ধাপে বাড়তি ভয়** (পদক্ষেপ → সাদা পোশাক → জ্বলন্ত চোখ) → ক্লাইম্যাক্স → ওপেন এন্ডিং। প্রতিটি ভয়ের মাঝে *যুক্তি* — এটাই দর্শককে আটকে রাখে।

**`kids_sheru` → ১৫s–১মিনিট, ৯:১৬** ([`prompts/kids_sheru_shorts.json`](../prompts/kids_sheru_shorts.json), ৭ ধাপ)
হুক (৩s) → সেটআপ ডায়ালগ → সমস্যা → সমাধান → **কাউন্টডাউন "এক দুই তিন"** → **পে-অফ "ওয়াও বাবা"** → মর্জার শেষ লাইন।

লম্বা গল্প এক কলে truncate হয়ে যায়, তাই [`longform.py`](../longform.py) প্রথমে আউটলাইন (টাইটেল, ডেসক্রিপশন, হ্যাশট্যাগ, অধ্যায়ের তালিকা) বানায়, তারপর অধ্যায় ধরে ধরে লেখে — প্রতিটি কল আগের অধ্যায়ের শেষাংশ পায়, যাতে গল্প একাকার থাকে।

### ম্যানুয়াল আপলোড বান্ডল

অটো আপলোড না হলে **কোনো এপিসোড হারায় না**। প্রতিটি রান শেষে [`bundle.py`](../bundle.py) `out/`-এ লিখে:

| ফাইল | কী |
|---|---|
| `video_<stamp>.mp4` | ভিডিও |
| `thumb_<stamp>.jpg` | **বাংলা থাম্বেল** ([`thumbnail.py`](../thumbnail.py)) |
| `title_<stamp>.txt` | টাইটেল |
| `description_<stamp>.txt` | ডেসক্রিপশন + হ্যাশট্যাগ |
| `hashtags_<stamp>.txt` | হ্যাশট্যাগ (প্রতি লাইনে একটি) |
| `report_<stamp>.json` | কোথায় হয়েছে / হয়নি, কারণসহ |

এগুলো CI-র artifact-এ যুক্ত হয় (১ দিন থাকে), আর রিপোর্টটি লগেও ছাপা হয়:

```
এপিসোড 15 (horror) — আপলোড রিপোর্ট
  ভিডিও      : video_20261225_101500.mp4
  থাম্বেল    : thumb_20261225_101500.jpg
  YouTube    : ❌ হয়নি — token.json পাওয়া যায়নি
  Facebook   : ❌ হয়নি — FB_PAGE_TOKEN সেট করা নেই
  ⚠️ ম্যানুয়াল আপলোড দরকার — out/ থেকে ফাইলগুলো নিন।
```

আপলোড ব্যর্থ হলেও এপিসোড নম্বর এগিয়ে যায় (`ADVANCE_ON_UPLOAD_FAILURE=0` দিলে থামে) — একই এপিসোড বারবার তৈরি না হয়, আর বান্ডলটি কাজ চোখে রাখে।

থাম্বেলে বাংলা লেখা সঠিকভাবে দেখাতে HarfBuzz দিয়ে শেপিং করা হয় (conjunct/মাত্রা) — PIL-এর সাধারণ `draw.text` এটা করে না। ফন্ট না পেলে থাম্বেল বাদ পড়ে, রেন্ডার ব্যর্থ হয় না।

> মোবাইলে নেট না থাকলেও ভিডিও তৈরি ও আপলোড হয় — সবকিছু GitHub Actions-এ ক্লাউডে চলে, ফোন দরকার নেই।

## AI Prompt Studio

ড্যাশবোর্ডের **Prompt Studio** সেকশনটি [`prompts/viral_pipeline_commands.json`](../prompts/viral_pipeline_commands.json) ক্যানোনিক্যাল কন্ট্রাক্ট অনুসরণ করে। প্রতিটি গল্প এই ক্রমে AI দিয়ে অটো-জেনারেট হয়:

```
/idea → /hook → /script → /storyboard → /caption
```

প্রিসেট কার্ডে ক্লিক করলে প্রম্পট টেক্সট দেখা যায়, এবং **Copy prompt / Copy full chain** দিয়ে ক্লিপবোর্ডে কপি করা যায়। প্রিসেটের বিবরণ ক্যানোনিক্যাল JSON-এর সাথে মিল রেখে `lib/prompts.ts`-এ রাখা হয়েছে; কন্ট্রাক্ট পরিবর্তন হলে এই ফাইলটি আপডেট করুন।

### Prompt helper (reference)

`scripts/prompt_helper.py` রিপো রুটের ক্যানোনিক্যাল JSON পড়ে অর্ডার যাচাই করে এবং পূর্ণ প্রম্পট চেইন তৈরি করে। এটি `run_daily.py` বা `.github/workflows/*` import/পরিবর্তন করে না।

```bash
cd web
python3 scripts/prompt_helper.py                 # পুরো চেইন
python3 scripts/prompt_helper.py --command /idea # একটি প্রিসেট
python3 scripts/prompt_helper.py --json          # কন্ট্রাক্ট JSON
python3 scripts/prompt_helper.py --context "Previous episode: The Signal"
```

## Team tab (multi-user)

ড্যাশবোর্ডের **Team** ট্যাবটি Supabase-এর `public.team_members` টেবিল থেকে দলের সদস্যদের তালিকা, ভূমিকা ও অবস্থা (active/away/offline) দেখায় — `videos`-এর মতো একই read-only anon-key + RLS মডেলে, কোনো browser write বা service-role key ছাড়াই। সার্চ ও status filter রয়েছে এবং আলাদা loading/empty/error state আছে।

টেবিলটি তৈরি করতে Supabase SQL Editor-এ [`supabase/team_members.sql`](supabase/team_members.sql) চালান:

```sql
-- (team_members.sql-এর সম্পূর্ণ SQL)
```

সদস্য যোগ করতে (server-side, service-role key দিয়ে) `sync_stub.py`-এর মতো একটি upsert helper ব্যবহার করা যেতে পারে, অথবা Supabase Table Editor থেকে সরাসরি row যোগ করা যায়। `avatar_url` দিলে ছবি দেখায়, না থাকলে নামের initials avatar দেখায়।

## Category ফিল্টার ও batch size

এপিসোড লাইব্রেরিতে **Category** ফিল্টার ট্যাব রয়েছে — `All` / `Horror` / `Kids Sheru`। মূল চ্যানেলটি `horror`; পরিবারের জন্য নিরাপদ **Sheru Bhai** kids shorts চ্যানেলটি `kids_sheru` (কনফিগ: [`prompts/kids_sheru_shorts.json`](../prompts/kids_sheru_shorts.json))। Prompt Studio-তে kids চ্যানেলের **`batch_size_per_run` (5)** ব্যাজ দেখানো হয়।

কলামটি যোগ করতে Supabase SQL Editor-এ [`supabase/videos.sql`](supabase/videos.sql) চালান (idempotent — বিদ্যমান row গুলো `horror` ডিফল্ট পায়):

```sql
alter table public.videos
  add column if not exists category text not null default 'horror';
```

কলামটি না থাকলেও ড্যাশবোর্ড ভাঙে না — পুরোনো row গুলো `horror` হিসেবে গণ্য হয়। `run_daily.py`-তে `CATEGORY` env দিয়ে কোনো ক্যাটাগরি নির্বাচন করা যায় (ডিফল্ট `horror`; `kids_sheru` দিলে `prompts/kids_sheru_shorts.json`-এর `/idea` প্রম্পট ব্যবহার হয়)।

## Vercel-এ ডিপ্লয়

1. পরিবর্তিত `web/` সহ repository GitHub-এ push করুন।
2. Vercel-এ **Add New Project → warstudio-yt repository** নির্বাচন করুন।
3. **Root Directory** অবশ্যগতভাবে `web` সেট করুন।
4. Framework Preset **Next.js**, Build Command `npm run build`, Install Command `npm install` রাখুন।
5. Environment Variables-এ দিন:
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - ঐচ্ছিক: `GITHUB_REPOSITORY`, `GITHUB_TOKEN`
6. Deploy করুন। প্রথম ডিপ্লয়ের পর `https://<your-domain>/api/workflow` খুলে Actions fallback ঠিক আছে কি না দেখুন।

Vercel-এ `.env.local` আপলোড করার দরকার নেই; env মানগুলো Vercel dashboard থেকে দিন।

## Cold start ও keep-alive

Free-tier Supabase প্রজেক্ট **~১ সপ্তাহ নিষ্ক্রিয় থাকলে pause** হয়ে যায়; pause থেকে resume করতে ৩০–৬০ সেকেন্ড লাগতে পারে, আর সেই সময় ড্যাশবোর্ড loading state-এ আটকে থাকতে পারে ("site loading not show")। এটি এড়াতে `vercel.json`-এ একটি **দৈনিক cron** (`/api/keepalive`) রাখা হয়েছে যা প্রতিদিন Supabase-কে একটি হালকা read query করে DB warm রাখে। CRON_SECRET সেট করলে শুধু Vercel-এর cron রিকোয়েস্ট গ্রহণযোগ্য হয়।

## Sync helper (reference)

`scripts/sync_stub.py` মূল `run_daily.py`-এর বিকল্প নয় এবং সেটিকে import করে না। এটি একটি row upsert করার উদাহরণ; id না দিলে নতুন UUID তৈরি হয়, একই id দিলে সেই row update হয়।

```bash
cd web
export SUPABASE_URL="https://your-project-ref.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-server-only-key"
python3 scripts/sync_stub.py <<'JSON'
{
  "episode_number": 12,
  "title": "Example episode",
  "platform": "youtube",
  "status": "queued",
  "duration_sec": 600
}
JSON
```

Service-role env শুধু trusted server/CI-তে রাখুন। এগুলো Vercel-এর browser build environment-এ `NEXT_PUBLIC_` নামে যোগ করবেন না। বিদ্যমান Python pipeline-এ sync যুক্ত করতে চাইলে পরে আলাদা, সতর্ক সমালোচনাযোগ্য পরিবর্তন হিসেবে `upsert_video()` call যোগ করা যেতে পারে—এই কাজে সেটি করা হয়নি।

## যাচাই

```bash
cd web
npm run typecheck
npm test
npm run build
```

`npm test` ডুপ্লিকেট/ফিল্টার/formatting, prompt preset এবং sync helper ও prompt helper-এর unit tests চালায়। Tests বাস্তব Supabase বা GitHub API-তে অনুরোধ পাঠায় না।
