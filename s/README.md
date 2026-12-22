# Development scripts

## Preview with Docker Compose

Use Bash and Docker with the Compose plugin. Start the Docker daemon and run these scripts from the checkout. They forward arguments and return the Compose exit status.

| Command | Effect |
| --- | --- |
| `s/up` | Serve the [documentation](http://127.0.0.1:8764/) and browse the [terminology files](http://127.0.0.1:8765/) locally. Use `s/up -d --build docs` to rebuild and run only the documentation in the background. |
| `s/down` | Stop and remove the project's containers and networks. Keep images and volumes by default. |
| `s/remove-containers-and-images` | Run `docker compose down --rmi local`. Also remove service images without a custom tag. The next start may need to rebuild them. Volumes are retained unless you pass `--volumes`. |

Keep unreviewed inputs out of `docs/` and `terms/`. These directories are mounted read-only and served as they appear in your checkout. Put local research under `.private/`, which is excluded from Git, the build context and the mounts.
