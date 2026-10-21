from collections import defaultdict, deque
from time import monotonic

from django.core.management.base import BaseCommand, CommandError

from apps.games.models import Challenge
from apps.graph.services import get_neighbors, get_order, get_page


class Command(BaseCommand):
    help = "Vérifie les défis dans le graphe des premiers voisins sémantiques."

    def add_arguments(self, parser):
        parser.add_argument("--max-depth", type=int, default=4)
        parser.add_argument("--max-pages", type=int, default=10000)
        parser.add_argument("--max-seconds", type=int, default=300)

    def handle(self, *args, **options):
        max_depth = options["max_depth"]
        max_pages = options["max_pages"]
        max_seconds = options["max_seconds"]

        if min(max_depth, max_pages, max_seconds) < 1:
            raise CommandError("Les limites doivent être supérieures à zéro.")

        groups = defaultdict(list)

        for challenge in Challenge.objects.filter(is_active=False):
            key = (challenge.start_page_id, challenge.neighbor_limit)
            groups[key].append(challenge)

        if not groups:
            self.stdout.write("Aucun défi inactif à vérifier.")
            return

        for (start_id, limit), challenges in groups.items():
            self.validate_group(
                start_id,
                limit,
                challenges,
                max_depth,
                max_pages,
                max_seconds,
            )

        self.stdout.write(
            "\nVérification terminée. Aucun défi n'a été modifié ou activé."
        )

    def validate_group(
        self,
        start_id,
        limit,
        challenges,
        max_depth,
        max_pages,
        max_seconds,
    ):
        start_page = get_page(start_id)
        if start_page is None:
            raise CommandError(f"Page de départ absente : {start_id}")

        order, version, _ = get_order(start_id, "out")
        if order != "semantic":
            raise CommandError(
                f"Classement sémantique incomplet pour le départ {start_id}."
            )

        self.stdout.write(
            f"\nDépart : {start_page['title']} | "
            f"{limit} voisins | version {version}",
            ending="\n",
        )

        targets = {challenge.target_page_id for challenge in challenges}
        remaining = set(targets)
        parents = {start_id: None}
        titles = {start_id: start_page["title"]}
        queue = deque([(start_id, 0)])
        found = {}

        started = monotonic()
        expanded = 0
        interruption = None

        while queue and remaining:
            page_id, depth = queue.popleft()

            if depth >= max_depth:
                continue

            if expanded >= max_pages:
                interruption = f"limite de {max_pages} pages analysées"
                break

            if monotonic() - started >= max_seconds:
                interruption = f"limite de {max_seconds} secondes"
                break

            order_before, version_before, _ = get_order(page_id, "out")
            if order_before != "semantic" or version_before != version:
                interruption = (
                    f"classement absent ou version différente "
                    f"sur la page {page_id}"
                )
                break

            result = get_neighbors(
                page_id=page_id,
                direction="out",
                limit=limit,
                after="0",
            )

            order_after, version_after, _ = get_order(page_id, "out")
            if (
                result["order"] != "semantic"
                or order_after != "semantic"
                or version_after != version
            ):
                interruption = (
                    f"classement modifié pendant la lecture de {page_id}"
                )
                break

            expanded += 1

            for neighbor in result["neighbors"]:
                neighbor_id = neighbor["page_id"]

                if neighbor_id in parents:
                    continue

                parents[neighbor_id] = page_id
                titles[neighbor_id] = neighbor["title"]
                queue.append((neighbor_id, depth + 1))

                if neighbor_id in remaining:
                    found[neighbor_id] = depth + 1
                    remaining.remove(neighbor_id)
                    self.stdout.write(
                        f"  Trouvé : {neighbor['title']} "
                        f"en {depth + 1} déplacements"
                    )

            if expanded % 100 == 0:
                self.stdout.write(
                    f"  {expanded} pages analysées | "
                    f"{len(remaining)} cible(s) restante(s)"
                )

        for challenge in challenges:
            target_id = challenge.target_page_id
            label = (
                f"{challenge.start_page_title} -> "
                f"{challenge.target_page_title}"
            )

            if target_id in found:
                path = []
                current = target_id

                while current is not None:
                    path.append(f"{titles[current]} [{current}]")
                    current = parents[current]

                path.reverse()

                self.stdout.write(
                    self.style.SUCCESS(
                        f"\nVALIDE | {label} | "
                        f"{found[target_id]} déplacements"
                    )
                )
                self.stdout.write("  " + " -> ".join(path))
                self.stdout.write(f"  Défi : {challenge.id}")

            elif interruption:
                self.stdout.write(
                    self.style.WARNING(
                        f"\nINCOMPLET | {label} | {interruption}"
                    )
                )

            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"\nNON TROUVE | {label} | "
                        f"aucun chemin en {max_depth} déplacements maximum"
                    )
                )

        self.stdout.write(
            f"\n{expanded} pages analysées en "
            f"{monotonic() - started:.1f} secondes."
        )