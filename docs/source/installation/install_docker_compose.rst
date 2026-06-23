.. _install_docker_compose:


Docker Compose test workflow
============================

The repository includes Docker Compose files for running ``pdm_utils`` against
a MariaDB container. This is intended for local testing of the database update
workflow without installing all command line dependencies on the host.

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

Compose mounts this directory at ``/opt/Cdd`` inside the container. The test
workflow passes that path to ``pdm_utils find_domains`` with ``--cdd-dir``.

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

Test workflow
_____________

The ``scripts/process_database_test.sh`` helper runs the main database update
steps but skips uploads, email notifications, and v6 downgrade/export steps.
It runs:

* ``update``
* ``phamerate``
* ``find_domains``
* ``find_transmembrane``
* current-schema SQL export

Run the test workflow with local DeepTMHMM::

    > export CDD_DIR=/path/to/Cdd
    > export DEEPTMHMM_HOME=/path/to/DeepTMHMM-Academic-License-v1.0
    > docker compose -f compose.yaml -f compose.deeptmhmm.yaml run --rm \
          -e RUN_MACHINE=local \
          -e CPUS=8 \
          --entrypoint bash \
          pdm-utils \
          /work/scripts/process_database_test.sh \
          /work/output \
          /work/docker/pdm_utils-compose.config \
          Actino_Draft \
          Actino_Draft

Run the same test workflow with remote DeepTMHMM/BioLib instead::

    > export CDD_DIR=/path/to/Cdd
    > docker compose run --rm \
          -e RUN_MACHINE=remote \
          -e CPUS=8 \
          --entrypoint bash \
          pdm-utils \
          /work/scripts/process_database_test.sh \
          /work/output \
          /work/docker/pdm_utils-compose.config \
          Actino_Draft \
          Actino_Draft

By default, the test script writes to a timestamped directory below
``compose-output``. To use a fixed output folder name, pass ``OUTPUT_FOLDER``::

    > docker compose -f compose.yaml -f compose.deeptmhmm.yaml run --rm \
          -e RUN_MACHINE=local \
          -e OUTPUT_FOLDER=my_test_run \
          --entrypoint bash \
          pdm-utils \
          /work/scripts/process_database_test.sh \
          /work/output \
          /work/docker/pdm_utils-compose.config \
          Actino_Draft

