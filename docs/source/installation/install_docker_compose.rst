.. _install_docker_compose:


Running pdm_utils with Docker Compose
=====================================

The repository includes Docker Compose files for running ``pdm_utils`` against
a MariaDB container without installing all command line dependencies on the
host.

The Compose workflow uses a named Docker volume for MariaDB data and bind
mounts local input/output directories:

* ``pdm-mariadb`` stores the MariaDB database state.
* ``./compose-output`` receives workflow output files.
* ``./docker`` and ``./scripts`` are mounted read-only into the container.
* ``CDD_DIR`` is mounted read-only at ``/opt/Cdd``.
* ``DEEPTMHMM_HOME`` is mounted read-only at ``/opt/deeptmhmm`` when the
  DeepTMHMM override file is used.

The CDD and DeepTMHMM academic-license files are not committed to the
repository and are not copied into the image.

Base image
__________

Build the base image and start MariaDB::

    > export CDD_DIR=/path/to/Cdd
    > docker compose build pdm-utils
    > docker compose up -d db

Load a database into the MariaDB volume if needed::

    > docker compose run --rm pdm-utils get_db server -db Actino_Draft \
          -c /work/docker/pdm_utils-compose.config

The Compose configuration mounts a MySQL client option file that forces local
client commands to use TCP instead of the Unix socket. This is needed because
the application container shares the database container's network namespace,
but it does not share the database container's filesystem socket.

CDD
___

The ``find_domains`` pipeline requires a local NCBI Conserved Domain Database.
Set ``CDD_DIR`` to the expanded CDD directory on the host before running
Compose commands::

    > export CDD_DIR=/path/to/Cdd

Compose mounts this directory at ``/opt/Cdd`` inside the container. Pass that
path to ``pdm_utils find_domains`` with ``--cdd-dir``.

Local DeepTMHMM
_______________

To test local DeepTMHMM execution, use both Compose files and point
``DEEPTMHMM_HOME`` to the extracted DeepTMHMM academic-license directory::

    > export CDD_DIR=/path/to/Cdd
    > export DEEPTMHMM_HOME=/path/to/DeepTMHMM-Academic-License-v1.0
    > docker compose -f compose.yaml -f compose.deeptmhmm.yaml build pdm-utils

The ``compose.deeptmhmm.yaml`` file is an override file. It is not standalone;
use it with ``compose.yaml``. The override builds a Python 3.8 DeepTMHMM
environment inside the image and mounts the licensed DeepTMHMM files at
runtime.

Running pipelines
_________________

The ``pdm-utils`` service runs ``pdm_utils`` directly, so any pipeline runs by
naming it after the service. For example, to search for conserved domains::

    > docker compose run --rm pdm-utils find_domains Actino_Draft \
          --cdd-dir /opt/Cdd -o /work/output \
          -c /work/docker/pdm_utils-compose.config

To search for transmembrane domains with local DeepTMHMM, add the override
file::

    > docker compose -f compose.yaml -f compose.deeptmhmm.yaml run --rm \
          pdm-utils find_transmembrane Actino_Draft -rm local \
          -o /work/output -c /work/docker/pdm_utils-compose.config

To use remote DeepTMHMM on BioLib instead, pass ``-rm remote`` and use
``compose.yaml`` alone.

Full processing pipeline
________________________

``scripts/process_database.sh`` runs the whole processing pipeline: it
retrieves and imports new genomes, updates the database, phamerates, searches
for conserved and transmembrane domains, exports the current schema and a
schema 6 copy, and uploads both. To run it without uploading or emailing
genome submitters, pass ``--no-upload`` and ``--no-email`` and ``-`` in place
of the upload key::

    > docker compose -f compose.yaml -f compose.deeptmhmm.yaml run --rm \
          --entrypoint bash \
          pdm-utils \
          /work/scripts/process_database.sh --no-upload --no-email \
          /work/output \
          /work/docker/pdm_utils-compose.config \
          - \
          Actino_Draft \
          Actino_Draft

The exports are written to a dated ``<YYYYMMDD>_phamerate`` directory below
``compose-output``. The script uses 8 CPUs and local DeepTMHMM by default;
override them with ``-e CPUS=...`` and ``-e RUN_MACHINE=remote``. The image
sets ``CDD_DIR`` to ``/opt/Cdd``, which the script passes to ``find_domains``.

