
from collections import Counter, deque
from functools import lru_cache
from random import Random
from time import monotonic

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.articles.models import Article
from apps.games.models import Challenge
from apps.graph.services import get_neighbors, get_order


# Catalogue initial d'articles connus.
SEED_TITLES = [
    # Histoire
    "Napoléon Ier",
    "Jules César",
    "Empire romain",
    "Révolution française",
    "Première Guerre mondiale",
    "Seconde Guerre mondiale",
    "Guerre froide",
    "Moyen Âge",
    "Renaissance",
    "Égypte antique",
    "Alexandre le Grand",
    "Charlemagne",

    # Géographie
    "France",
    "Japon",
    "Chine",
    "États-Unis",
    "Italie",
    "Russie",
    "Brésil",
    "Australie",
    "Paris",
    "Londres",
    "New York",
    "Rome",
    "Océan Atlantique",
    "Sahara",
    "Alpes",

    # Sciences
    "Albert Einstein",
    "Isaac Newton",
    "Marie Curie",
    "Physique",
    "Mathématiques",
    "Chimie",
    "Astronomie",
    "Énergie nucléaire",
    "Relativité générale",
    "Évolution",
    "ADN",
    "Soleil",
    "Lune",
    "Mars (planète)",
    "Système solaire",
    "Trou noir",

    # Technologie
    "Internet",
    "Informatique",
    "Intelligence artificielle",
    "Robotique",
    "Ordinateur",
    "Google",
    "Microsoft",
    "Apple",
    "Python (langage)",
    "Airbus",
    "Boeing",
    "Concorde (avion)",
    "Satellite artificiel",

    # Culture
    "Léonard de Vinci",
    "Victor Hugo",
    "William Shakespeare",
    "Les Misérables",
    "Cinéma",
    "Musique",
    "Photographie",
    "Tour Eiffel",
    "Musée du Louvre",
    "Titanic",

    # Sport et divertissement
    "Football",
    "Basket-ball",
    "Tennis",
    "Jeux olympiques",
    "Formule 1",
    "Échecs",
    "Minecraft",
    "Pokémon",
    "Jeu vidéo",

    # Nature
    "Chat",
    "Chien",
    "Lion",
    "Tigre",
    "Éléphant",
    "Dinosaure",
    "Requin",
    "Baleine",
    "Forêt",
    "Volcan",
    "Océan",
    "Climat",
]


@lru_cache(maxsize=20000)
def load_neighbors(page_id, semantic_version):
    """
    Récupère exclusivement les 20 premiers
    voisins sémantiques d'une page.
    """

    order, version, _ = get_order(
        page_id,
        "out",
    )

    if (
        order != "semantic"
        or version != semantic_version
    ):
        return None

    result = get_neighbors(
        page_id=page_id,
        direction="out",
        limit=20,
        after="0",
    )

    order_after, version_after, _ = get_order(
        page_id,
        "out",
    )

    if (
        result["order"] != "semantic"
        or order_after != "semantic"
        or version_after != semantic_version
    ):
        raise CommandError(
            "Le classement sémantique a changé "
            "pendant la génération."
        )

    return tuple(
        neighbor["page_id"]
        for neighbor in result["neighbors"]
    )


def reconstruct_path(parents, target_id):

    path = []
    current = target_id

    while current is not None:

        path.append(current)
        current = parents[current]

    path.reverse()

    return path


def explore(
    *,
    start_id,
    semantic_version,
    max_depth,
    max_pages,
    max_seconds,
):

    parents = {
        start_id: None,
    }

    depths = {
        start_id: 0,
    }

    queue = deque([start_id])

    expanded = 0
    started = monotonic()
    complete = True

    while queue:

        page_id = queue.popleft()
        depth = depths[page_id]

        if depth >= max_depth:
            continue

        if (
            expanded >= max_pages
            or monotonic() - started >= max_seconds
        ):
            complete = False
            break

        neighbors = load_neighbors(
            page_id,
            semantic_version,
        )

        expanded += 1

        if neighbors is None:

            # Ne jamais emprunter une page dont
            # le classement n'est pas garanti.
            complete = False
            continue

        for neighbor_id in neighbors:

            if neighbor_id in parents:
                continue

            parents[neighbor_id] = page_id
            depths[neighbor_id] = depth + 1

            queue.append(neighbor_id)

    return parents, depths, expanded, complete


class Command(BaseCommand):

    help = (
        "Génère des défis réalisables avec "
        "les 20 premiers voisins sémantiques."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--count",
            type=int,
            default=500,
        )

        parser.add_argument(
            "--min-depth",
            type=int,
            default=2,
        )

        parser.add_argument(
            "--max-depth",
            type=int,
            default=4,
        )

        parser.add_argument(
            "--per-start",
            type=int,
            default=10,
        )

        parser.add_argument(
            "--max-pages",
            type=int,
            default=2000,
        )

        parser.add_argument(
            "--max-seconds",
            type=int,
            default=60,
        )

        parser.add_argument(
            "--seed",
            type=int,
            default=42,
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

        parser.add_argument(
            "--execute",
            action="store_true",
        )

        parser.add_argument(
            "--activate",
            action="store_true",
        )

    def handle(self, *args, **options):

        count = options["count"]
        min_depth = options["min_depth"]
        max_depth = options["max_depth"]
        per_start = options["per_start"]

        execute = (
            options["execute"]
            and not options["dry_run"]
        )

        activate = (
            execute
            and options["activate"]
        )

        if min_depth < 1 or max_depth < min_depth:
            raise CommandError(
                "Profondeurs invalides."
            )

        if max_depth > 5:
            raise CommandError(
                "La profondeur maximale est 5."
            )

        if min(
            count,
            per_start,
            options["max_pages"],
            options["max_seconds"],
        ) < 1:
            raise CommandError(
                "Les limites doivent être positives."
            )

        load_neighbors.cache_clear()

        rng = Random(options["seed"])

        articles = dict(
            Article.objects.filter(
                title__in=SEED_TITLES,
            ).values_list(
                "page_id",
                "title",
            )
        )

        if not articles:
            raise CommandError(
                "Aucun article de référence trouvé."
            )

        start_ids = sorted(articles)
        rng.shuffle(start_ids)

        existing = set(
            Challenge.objects.values_list(
                "start_page_id",
                "target_page_id",
            )
        )

        existing_per_start = Counter(
            start_id
            for start_id, _ in existing
        )

        generated = []
        distribution = Counter()

        started = monotonic()

        self.stdout.write(
            f"Articles de référence : {len(articles)}"
        )

        self.stdout.write(
            f"Couples déjà existants : {len(existing)}"
        )

        self.stdout.write(
            f"Objectif : {count} nouveaux défis"
        )

        self.stdout.write(
            "Mode : "
            + ("écriture" if execute else "simulation")
        )

        for start_id in start_ids:

            if len(generated) >= count:
                break

            capacity = (
                per_start
                - existing_per_start[start_id]
            )

            if capacity <= 0:
                continue

            order, version, _ = get_order(
                start_id,
                "out",
            )

            if order != "semantic" or not version:
                continue

            parents, depths, expanded, complete = explore(
                start_id=start_id,
                semantic_version=version,
                max_depth=max_depth,
                max_pages=options["max_pages"],
                max_seconds=options["max_seconds"],
            )

            candidates = [
                target_id
                for target_id in sorted(articles)
                if target_id != start_id
                and target_id in depths
                and min_depth <= depths[target_id] <= max_depth
                and (start_id, target_id) not in existing
            ]

            rng.shuffle(candidates)

            # Privilégier les parcours en trois clics.
            candidates.sort(
                key=lambda target_id: abs(
                    depths[target_id] - 3
                )
            )

            selected = candidates[
                :min(
                    capacity,
                    count - len(generated),
                )
            ]

            self.stdout.write(
                f"\n{articles[start_id]} : "
                f"{expanded} pages analysées, "
                f"{len(candidates)} cibles possibles"
                + ("" if complete else " (recherche partielle)")
            )

            for target_id in selected:

                distance = depths[target_id]

                path = reconstruct_path(
                    parents,
                    target_id,
                )

                generated.append(
                    {
                        "start_page_id": start_id,
                        "start_page_title": articles[start_id],
                        "target_page_id": target_id,
                        "target_page_title": articles[target_id],
                        "shortest_path_length": distance,
                        "semantic_version": version,
                    }
                )

                existing.add(
                    (start_id, target_id)
                )

                existing_per_start[start_id] += 1
                distribution[distance] += 1

                self.stdout.write(
                    f"  {articles[start_id]} -> "
                    f"{articles[target_id]} "
                    f"({distance} déplacements)"
                )

                self.stdout.write(
                    "  Chemin : "
                    + " -> ".join(
                        str(page_id)
                        for page_id in path
                    )
                )

        created = 0

        if execute:

            with transaction.atomic():

                for item in generated:

                    _, was_created = (
                        Challenge.objects.get_or_create(
                            start_page_id=item[
                                "start_page_id"
                            ],
                            target_page_id=item[
                                "target_page_id"
                            ],
                            version=1,
                            defaults={
                                "start_page_title": item[
                                    "start_page_title"
                                ],
                                "target_page_title": item[
                                    "target_page_title"
                                ],
                                "time_limit_seconds": 300,
                                "neighbor_limit": 20,
                                "shortest_path_length": item[
                                    "shortest_path_length"
                                ],
                                "semantic_version": item[
                                    "semantic_version"
                                ],
                                "validated_at": timezone.now(),
                                "is_active": activate,
                            },
                        )
                    )

                    created += int(was_created)

        self.stdout.write(
            "\n--- Résultats ---"
        )

        self.stdout.write(
            f"Défis trouvés : {len(generated)}"
        )

        for distance in sorted(distribution):

            self.stdout.write(
                f"{distance} déplacements : "
                f"{distribution[distance]}"
            )

        self.stdout.write(
            f"Défis enregistrés : {created}"
        )

        self.stdout.write(
            f"Activation : {'oui' if activate else 'non'}"
        )

        self.stdout.write(
            f"Durée : {monotonic() - started:.1f} secondes"
        )

        self.stdout.write(
            f"Cache : {load_neighbors.cache_info()}"
        )
