/**
 * Silhouettes de formes connues (voiture, avion, bâtiment…) dessinées sur canvas.
 * Chaque chemin est défini dans un repère 100×100 et mis à l'échelle de l'élément.
 */
(function () {
    const ICON_SHAPES = {
        car: {
            label: 'Voiture',
            description: 'side-view car silhouette',
            path: 'M10 60 L18 42 Q22 34 32 34 L68 34 Q78 34 82 42 L90 60 L92 60 Q94 60 94 64 L94 74 Q94 78 90 78 L84 78 Q84 90 72 90 Q60 90 60 78 L40 78 Q40 90 28 90 Q16 90 16 78 L10 78 Q6 78 6 74 L6 64 Q6 60 10 60 Z M30 42 L70 42 L78 58 L22 58 Z'
        },
        plane: {
            label: 'Avion',
            description: 'top-view airplane silhouette',
            path: 'M50 5 L56 12 L56 40 L94 58 L94 66 L56 58 L56 80 L70 90 L70 96 L50 90 L30 96 L30 90 L44 80 L44 58 L6 66 L6 58 L44 40 L44 12 Z'
        },
        building: {
            label: 'Bâtiment',
            description: 'multi-storey building facade with windows',
            path: 'M20 95 L20 10 L80 10 L80 95 Z M32 22 L44 22 L44 32 L32 32 Z M56 22 L68 22 L68 32 L56 32 Z M32 38 L44 38 L44 48 L32 48 Z M56 38 L68 38 L68 48 L56 48 Z M32 54 L44 54 L44 64 L32 64 Z M56 54 L68 54 L68 64 L56 64 Z M32 70 L44 70 L44 80 L32 80 Z M56 70 L68 70 L68 80 L56 80 Z'
        },
        house: {
            label: 'Maison',
            description: 'house silhouette with roof, door and windows',
            path: 'M50 5 L95 45 L85 45 L85 95 L15 95 L15 45 L5 45 Z M24 52 L40 52 L40 66 L24 66 Z M60 52 L76 52 L76 66 L60 66 Z M42 95 L42 72 L58 72 L58 95 Z'
        },
        tree: {
            label: 'Arbre',
            description: 'tree silhouette with round crown and trunk',
            path: 'M80 38 A30 30 0 1 0 20 38 A30 30 0 1 0 80 38 Z M42 70 L58 70 L58 95 L42 95 Z'
        },
        person: {
            label: 'Personne',
            description: 'standing human figure silhouette',
            path: 'M64 18 A14 14 0 1 0 36 18 A14 14 0 1 0 64 18 Z M30 40 Q30 36 36 36 L64 36 Q70 36 70 40 L70 62 L62 62 L62 95 L54 95 L54 70 L46 70 L46 95 L38 95 L38 62 L30 62 Z'
        },
        boat: {
            label: 'Bateau',
            description: 'sailboat silhouette with two sails and a hull',
            path: 'M10 60 L90 60 L76 85 L24 85 Z M50 10 L50 55 L22 55 Z M56 25 L56 55 L80 55 Z'
        },
        star: {
            label: 'Étoile',
            description: 'five-pointed star',
            path: 'M50 7 L60.6 37.4 L92.8 38.1 L67.1 57.6 L76.4 88.4 L50 70 L23.6 88.4 L32.9 57.6 L7.2 38.1 L39.4 37.4 Z'
        }
    };

    /**
     * Dessine une silhouette connue. Retourne false si le type n'est pas une silhouette connue.
     */
    function drawIconShape(ctx, iconType, x, y, width, height) {
        const icon = ICON_SHAPES[iconType];
        if (!icon) return false;

        const matrix = new DOMMatrix().translate(x, y).scale(width / 100, height / 100);
        const path = new Path2D();
        path.addPath(new Path2D(icon.path), matrix);

        ctx.fill(path, 'evenodd');
        ctx.stroke(path);
        return true;
    }

    /**
     * Remplit les boutons d'aperçu (.shape-preview[data-icon-preview]) avec la silhouette correspondante.
     */
    function renderIconPreviews() {
        document.querySelectorAll('[data-icon-preview]').forEach(el => {
            const icon = ICON_SHAPES[el.dataset.iconPreview];
            if (!icon) return;
            el.innerHTML = `<svg viewBox="0 0 100 100" width="100%" height="100%"><path d="${icon.path}" fill="rgba(255, 215, 0, 0.55)" fill-rule="evenodd" stroke="#FFD700" stroke-width="4"/></svg>`;
        });
    }

    window.ICON_SHAPES = ICON_SHAPES;
    window.drawIconShape = drawIconShape;

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', renderIconPreviews);
    } else {
        renderIconPreviews();
    }
})();
