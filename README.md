**Quobly Backends**

# Example Notebooks

## Build the container

Choose the container engine explicitly:

```sh
./build.sh --podman   # or --docker
```

## Run

Copy `notebooks.env.example` to `notebooks.env` and update its content.

```sh
./run.sh --podman     # or --docker
```

## Container engine

Both `build.sh` and `run.sh` require you to select the engine with either
`--docker` or `--podman`. The choice is mandatory and cannot be omitted.
