/* =========================================================
   ART PORTFOLIO
   Main JavaScript
   ========================================================= */


/* =========================
   MOBILE NAVIGATION
   ========================= */

const menuToggle = document.querySelector(".menu-toggle");
const navLinks = document.querySelector(".nav-links");


if (menuToggle && navLinks) {

    menuToggle.addEventListener("click", () => {

        const isOpen =
            navLinks.classList.toggle("active");

        menuToggle.setAttribute(
            "aria-expanded",
            isOpen
        );

    });


    /* Close menu after selecting a page */

    navLinks.querySelectorAll("a").forEach(link => {

        link.addEventListener("click", () => {

            navLinks.classList.remove("active");

            menuToggle.setAttribute(
                "aria-expanded",
                "false"
            );

        });

    });

}


/* =========================
   PORTFOLIO MASONRY
   ========================= */

document.querySelectorAll(".portfolio-grid").forEach(grid => {
    const cards = Array.from(grid.querySelectorAll('.art-card[data-image]:not([data-image=""])'));
    if (!cards.length || !("ResizeObserver" in window)) return;

    grid.classList.add("is-masonry");
    const resizeCards = () => {
        const gap = parseFloat(getComputedStyle(grid).getPropertyValue("--gallery-gap")) || 18;
        cards.forEach(card => {
            const span = Math.ceil(card.getBoundingClientRect().height + gap);
            card.style.gridRowEnd = "span " + span;
        });
    };

    resizeCards();
    const observer = new ResizeObserver(resizeCards);
    cards.forEach(card => observer.observe(card));
});


/* =========================
   ARTWORK LIGHTBOX
   ========================= */

const lightbox = document.getElementById("lightbox");
const lightboxImage = document.getElementById("lightbox-image");
const lightboxTitle = document.getElementById("lightbox-title");
const lightboxStatus = document.getElementById("lightbox-status");
const lightboxClose = document.querySelector(".lightbox-close");

if (lightbox && lightboxImage && lightboxTitle && lightboxStatus && lightboxClose) {
    let lastCard = null;
    let previousOverflow = "";

    const showImage = () => {
        if (!lightbox.open) return;
        lightboxImage.hidden = false;
        lightboxStatus.textContent = "";
    };

    const showImageError = () => {
        if (!lightbox.open) return;
        lightboxImage.hidden = true;
        lightboxStatus.textContent = "This artwork couldn't load. Please try again.";
    };

    lightboxImage.addEventListener("load", showImage);
    lightboxImage.addEventListener("error", showImageError);

    document.querySelectorAll(".art-card").forEach(card => {
        card.addEventListener("click", () => {
            const thumbnail = card.querySelector("img");
            const image = card.dataset.image?.trim() || thumbnail?.getAttribute("src");
            if (!image || lightbox.open) return;

            const title = card.querySelector(".art-info")?.textContent.trim()
                || card.dataset.title || "Artwork";

            lastCard = card;
            previousOverflow = document.body.style.overflow;
            lightboxTitle.textContent = title;
            lightboxImage.alt = title;
            lightboxImage.hidden = true;
            lightboxStatus.textContent = "Loading artwork…";

            lightbox.showModal();
            document.body.style.overflow = "hidden";
            lightboxImage.src = image;

            // A cached image may already be loaded.
            if (lightboxImage.complete && lightboxImage.naturalWidth > 0) showImage();
        });
    });

    lightboxClose.addEventListener("click", () => lightbox.close());

    lightbox.addEventListener("click", event => {
        if (event.target === lightbox) lightbox.close();
    });

    // The native dialog also supports Escape and keeps keyboard focus inside.
    lightbox.addEventListener("close", () => {
        lightboxImage.hidden = true;
        lightboxImage.removeAttribute("src");
        lightboxStatus.textContent = "";
        document.body.style.overflow = previousOverflow;
        if (lastCard) lastCard.focus({ preventScroll: true });
    });
}


/* =========================
   IMAGE LOADING
   ========================= */

// Never permanently hide the reusable lightbox image after an error.
document.querySelectorAll("img:not(#lightbox-image)").forEach(image => {
    image.addEventListener("error", () => {
        image.style.display = "none";
    });
});


/* =========================
   CURRENT PAGE
   ========================= */

/*
   Automatically highlights the
   current page in the navigation.
*/

const currentPage =
    window.location.pathname
        .split("/")
        .pop() || "index.html";


document.querySelectorAll(".nav-links a").forEach(link => {

    const linkPage =
        link.getAttribute("href");

    if (linkPage === currentPage) {

        link.classList.add("active");

    }

});
