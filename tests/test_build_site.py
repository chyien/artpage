import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

from PIL import Image
from scripts.build_site import build


class BuildSiteTest(unittest.TestCase):
    def test_previews_preserve_originals_and_display_proportions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            root.mkdir()
            (root / "images" / "nested").mkdir(parents=True)
            source = root / "images" / "nested" / "a space.PNG"
            Image.effect_noise((1500, 1000), 45).convert("RGB").save(source)
            unused = root / "images" / "unused.PNG"
            Image.new("RGB", (40, 40), "blue").save(unused)
            original = source.read_bytes()

            # Source paths include spaces; the gallery must preserve data-image.
            src = 'images/nested/a space.PNG'
            card = (
                f'<button class="art-card" data-image="{src}">'
                f'<img src="{src}" alt=""><span>Artwork</span></button>'
            )
            portfolio = "<main>" + card * 4 + '<img id="lightbox-image" hidden></main>'
            home = f'<img src="{src}">'
            (root / "index.html").write_text(home, encoding="utf-8")
            (root / "portfolio.html").write_text(portfolio, encoding="utf-8")
            (root / "requirements.txt").write_text("Pillow\n")
            (root / "script.js").write_text("/* demo */")

            output = Path(directory) / "published"
            build(root, output)

            self.assertEqual(source.read_bytes(), original)
            self.assertEqual((output / src).read_bytes(), original)
            self.assertEqual((root / "portfolio.html").read_text(), portfolio)
            self.assertEqual((root / "index.html").read_text(), home)
            self.assertTrue((output / ".nojekyll").is_file())
            self.assertTrue((output / "script.js").is_file())
            self.assertFalse((output / "requirements.txt").exists())
            self.assertFalse(list((output / "images/previews").glob("*unused*")))

            from html.parser import HTMLParser
            imgs = []
            class Parser(HTMLParser):
                def handle_starttag(self, tag, attrs):
                    if tag == "img":
                        imgs.append(dict(attrs))

            rendered = (output / "portfolio.html").read_text()
            Parser().feed(rendered)
            self.assertEqual(rendered.count(f'data-image="{src}"'), 4)
            self.assertEqual(len(imgs), 5)
            for i, info in enumerate(imgs[:4]):
                self.assertEqual(info["width"], "1500")
                self.assertEqual(info["height"], "1000")
                self.assertEqual(info["loading"], "eager" if i < 3 else "lazy")
                self.assertIn("srcset", info)
                self.assertIn("%20", info["src"])
                self.assertIn("480w", info["srcset"])
                preview = output / unquote(info["src"])
                with Image.open(source) as original_image, Image.open(preview) as image:
                    self.assertEqual(image.size, (480, 320))
                    expected = original_image.resize(image.size, Image.Resampling.LANCZOS)
                    # Lossless WebP adds no encoding degradation to the resized pixels.
                    self.assertEqual(image.convert("RGB").tobytes(), expected.tobytes())
                self.assertLess(preview.stat().st_size, len(original))
                for entry in info["srcset"].split(", "):
                    url, descriptor = entry.rsplit(" ", 1)
                    target = output / unquote(url)
                    self.assertTrue(target.exists())
                    with Image.open(target) as image:
                        self.assertEqual(image.width, int(descriptor[:-1]))

            self.assertNotIn("src", imgs[4])
            self.assertNotIn("loading", imgs[4])
            self.assertIn('fetchpriority="high"', (output / "index.html").read_text())

    def test_missing_or_unusual_images_are_not_broken_by_the_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            (root / "images").mkdir(parents=True)
            animated = root / "images/animation.gif"
            Image.new("RGB", (20, 20), "red").save(
                animated, save_all=True, append_images=[Image.new("RGB", (20, 20), "blue")],
                duration=100, loop=0,
            )
            (root / "portfolio.html").write_text(
                '<img src="images/missing.png"><img src="images/animation.gif">'
                '<img src="https://example.com/external.png">',
                encoding="utf-8",
            )
            output = Path(directory) / "published"
            build(root, output)
            result = (output / "portfolio.html").read_text()
            self.assertIn('src="images/missing.png"', result)
            self.assertIn('src="images/animation.gif"', result)
            self.assertIn('<img src="https://example.com/external.png">', result)
            self.assertEqual(animated.read_bytes(), (output / "images/animation.gif").read_bytes())
            self.assertNotIn("srcset", result)


if __name__ == "__main__":
    unittest.main()
