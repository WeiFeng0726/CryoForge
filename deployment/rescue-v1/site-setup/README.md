# Native tool installation for the 9W9H tutorial

Use new prefixes or read-only site modules. Do not overwrite another user's Chimera or modify an active Phenix installation. This inventory concerns Linux x86-64; the Python environment for CryoForge is separate from those of Phenix, Chimera and Scipion. Public vendor software must be obtained under its own terms. The exact commands below for source builds describe the reference configuration; compatibility of unrelated vendor releases is not implied.

## Phenix, CCP-EM and Bsoft

Obtain [Phenix 2.0-5936](https://phenix-online.org/download/) for the target system. Follow the installation instructions supplied with that distribution. Set `phenix` to the directory containing `phenix_env.sh` and `bin/phenix.validation_cryoem`. Install [CCP-EM v1](https://www.ccpem.ac.uk/software/downloads/) 1.6.0 with its Coot dictionaries and `bin/coot-mini-rsr`. Install [Bsoft](https://bsoft.ws/) 2.1.0; set its prefix to the directory with `bin/blocres` and its libraries. Preserve the installed trees. GUI viewers such as ChimeraX are optional for reviewing the final CIF; they do not replace these repair backends.

## Chimera classic and the MapQ reporting adapter

Install the authorized Linux distribution of [UCSF Chimera classic](https://www.cgl.ucsf.edu/chimera/) 1.19 into a **dedicated prefix**. The reference backend uses an upstream MapQ CLI and the included patch to its *report writer*. The patch handles missing Q values and empty groups in reporting; it is not a new acceptance criterion. To reproduce the checked installation (Linux LF files):

```bash
export DEP=/absolute/path/to/CryoForge/deployment/rescue-v1
export CHIMERA=/absolute/path/to/dedicated/chimera
git clone https://github.com/gregdp/mapq.git mapq-source
cd mapq-source
git checkout --detach c3bdf305677f5f9fc4b69aa404b834d9d3a75937
git apply --check "$DEP/site-setup/mapq-report.patch"
git apply "$DEP/site-setup/mapq-report.patch"
echo 'd80c48ca582f50abb1345d4d1f3772fce24f700402aeb3a31cb8ce6ccc9d0bfd  mapq/qscores.py' | sha256sum -c -
echo '6036e73cadd4e5f353287f6c6ca69bcda7a14d960e517d7290f7aa107dd63607  mapq/mapq_cmd.py' | sha256sum -c -
test ! -e "$CHIMERA/share/mapq" && cp -R mapq "$CHIMERA/share/mapq"
```

If the target directory already exists, inspect its checksums rather than overwriting it. In the site JSON, set `chimera` to the dedicated prefix and `mapq_cmd` to the absolute path to `mapq-source/mapq/mapq_cmd.py`. The upstream copyright and license are in [MapQ-LICENSE](MapQ-LICENSE).

## Scipion and the Xmipp build tree

Install [Scipion](https://scipion-em.github.io/docs/release-3.0.0/docs/scipion-modes/how-to-install.html) with its [Xmipp plugin](https://github.com/I2PC/scipion-em-xmipp). The reference versions are scipion-app 3.8.3, scipion-pyworkflow 3.11.6, scipion-em 3.11.0 and scipion-em-xmipp 28.0.1. Set `scipion` to the **Python environment prefix** containing `bin/python` and the matching shared libraries, not to the directory of the Scipion launcher.

For this FSC-Q backend, keep a source build. Set `SCIPION_ENV` to that prefix and `PHENIX` to the separately installed Phenix root. Use CMake >=3.17, matching C/C++ compilers, Python development headers and NumPy, the development packages for HDF5 (C and C++), FFTW, TIFF, JPEG and SQLite, and upstream build prerequisites. The following pins identify the reference Git source trees, not floating default branches. Build on an allocated build node according to site policy.

```bash
git clone https://github.com/I2PC/xmipp3.git xmipp-site
cd xmipp-site
git checkout --detach c510c68656a10730dcd27ce7fd1a2a04e1292157
git clone https://github.com/I2PC/xmippCore.git src/xmippCore
git -C src/xmippCore checkout --detach 8c51212b3b1a99deb7a980a614aeac1a8034281d
git clone https://github.com/I2PC/xmippViz.git src/xmippViz
git -C src/xmippViz checkout --detach 6a7d3a1fbc367df054190923dc9acc7cc6605d8d
cmake -S . -B build-site -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$SCIPION_ENV" -DPython3_EXECUTABLE="$SCIPION_ENV/bin/python" \
  -DCMAKE_C_COMPILER="$PHENIX/bin/x86_64-conda-linux-gnu-gcc" \
  -DCMAKE_CXX_COMPILER="$PHENIX/bin/x86_64-conda-linux-gnu-g++" \
  -DBUILD_TESTING=OFF -DXMIPP_USE_CUDA=OFF -DXMIPP_USE_MPI=OFF \
  -DXMIPP_USE_MATLAB=OFF -DXMIPP_LINK_TO_SCIPION=ON
cmake --build build-site --parallel 4
```

Set `xmipp_build` to the absolute path of `build-site`. Verify each tool listed in [the guide](../INSTALL.md). If a binary exists but fails to load, use `ldd` on it on a compute node and resolve missing libraries in the native installation. Do not change QC settings to work around a tool failure. Native builds may require network access for upstream dependencies; stage them according to your site's software policy.
