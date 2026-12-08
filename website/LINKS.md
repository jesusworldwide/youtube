# Website links for video descriptions

Base: **https://jesusisworldwide.vercel.app**

These paths are fixed. They stay the same when a file moves in Google Drive, a cover changes or the giving provider changes, so they are safe to put in video descriptions, pinned comments and community posts. (If a custom domain is added later, keep these same paths on it.)

| Use | Link |
|---|---|
| Home | `https://jesusisworldwide.vercel.app/` |
| The free library (all titles) | `https://jesusisworldwide.vercel.app/library` |
| One title's page | `https://jesusisworldwide.vercel.app/library/<slug>` |
| Straight to a title's free download | `https://jesusisworldwide.vercel.app/download/<slug>` |
| A specific format | `https://jesusisworldwide.vercel.app/download/<slug>/epub` (or `/pdf`) |
| A category | `https://jesusisworldwide.vercel.app/library?category=Bible%20Study%20Guides` |
| Give / support the work | `https://jesusisworldwide.vercel.app/donate` (`/give` also works) |
| All campaigns | `https://jesusisworldwide.vercel.app/campaigns` |
| One campaign | `https://jesusisworldwide.vercel.app/campaigns/<slug>` |
| Give towards one cause | `https://jesusisworldwide.vercel.app/donate?cause=<slug>` |

`<slug>` for a title is the `slug` field in `content/library/catalog.json` (written by the library session). For example, the first planned title is `walking-with-god`. Use only slugs that are in the catalogue.

Campaign slugs (from `website/data/campaigns.json`):

| Cause | Slug | Link |
|---|---|---|
| The needy | `needy` | `/campaigns/needy` |
| The homeless | `homeless` | `/campaigns/homeless` |
| Widows | `widows` | `/campaigns/widows` |
| The sick | `the-sick` | `/campaigns/the-sick` |
| Orphans | `orphans` | `/campaigns/orphans` |
| People with cancer | `cancer` | `/campaigns/cancer` |

## How to use them in a description

- Point to the **title page** (`/library/<slug>`) rather than `/download/<slug>` in most descriptions. The page shows what the book is and has the download button. Use `/download/<slug>` only where a direct download is clearly what the viewer expects ("Download the free study guide").
- A title whose `status` isn't `"ready"`, or that has no download link yet, shows **Coming soon**. `/download/<slug>` then shows a friendly "coming soon" page and doesn't send anyone to a broken link. So it's fine to link a title before its file is uploaded. Still, only promise a download in the words of a description once the title is ready.
- Keep giving optional and gentle. For example: *"Everything in our library is free. If you'd like to support our work with widows, orphans and the sick: https://jesusisworldwide.vercel.app/donate"*.
- Until the owner adds the giving link (see `website/js/config.js`), `/donate` says "Online giving opens soon" and offers the contact email. Hold back on adding donate links to many videos until the link is live.

## Example lines

```
📚 Free Christian books and Bible study guides: https://jesusisworldwide.vercel.app/library
📖 Free study guide for this story: https://jesusisworldwide.vercel.app/library/joseph-pit-to-palace
🤝 Support our work with the needy, widows, orphans and the sick: https://jesusisworldwide.vercel.app/donate
```

These links work only after the new site is deployed. Before that, they show Vercel's 404 page.
