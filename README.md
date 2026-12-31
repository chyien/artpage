# Chyien's Art Page

## Adding a drawing

1. Upload the original image to `images/` (PNG, JPEG or WebP).
2. In `portfolio.html`, fill in an existing card or add a new one. Set both the image's `src` and the button's `data-image` to the original file path, as before.
3. Commit your changes to `main`. The Pages workflow generates responsive WebP previews and publishes the optimized site automatically. You do not need to upload preview files.

Keep the spelling and capitalization of the image filename consistent. You can leave `width` and `height` off a new card; the build fills them in.

```html
<button type="button" class="art-card" data-image="images/new-drawing.PNG"
    data-title="New Drawing" aria-haspopup="dialog">
    <img src="images/new-drawing.PNG" alt="">
    <span class="art-info">New Drawing</span>
</button>
```

The original files are copied unchanged for full-resolution viewing. Only the deployed HTML uses responsive, lossless-compressed WebP previews. Resizing a preview changes its pixel dimensions, not the original. Animation and unsupported color formats are kept as originals.

## One-time GitHub Pages setup

Under **Settings → Pages → Build and deployment → Source**, choose **GitHub Actions**. The included workflow is named **Build and deploy optimized art page**. If the initial deployment has not run, go to Actions, open this workflow, and choose **Run workflow** on the main branch. Later pushes to main trigger it automatically.

## Local build (optional)

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/build_site.py --output _site
```

Use an empty output directory. The generated `_site/` directory is intentionally not committed.
