import asyncio
import gc
import itertools
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile

import dill
import numpy as np
import pytest
import pytest_asyncio

# Disable MCP server before any AMI imports. The MCP server thread leaks
# across tests and can deadlock at interpreter shutdown (zmq context
# termination racing with the logging module's lock), so it must stay off
# for every test run regardless of which files are collected.
os.environ["AMI_DISABLE_MCP"] = "1"

# Run Qt headless by default so GUI tests don't depend on a working X display.
# setdefault lets developers override it (e.g. QT_QPA_PLATFORM=xcb) to watch the windows.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ami.multiproc as mp  # noqa: E402

try:
    import psana
except ImportError:
    psana = None
try:
    import p4p
except ImportError:
    p4p = None
try:
    import pyarrow as pa
except ImportError:
    pa = None
try:
    import h5py
except ImportError:
    h5py = None

import time  # noqa: E402

from ami.asyncqt import QEventLoop  # noqa: E402
from ami.client import GraphMgrAddress  # noqa: E402
from ami.comm import GraphCommHandler  # noqa: E402
from ami.flowchart.library.Operators import MeanVsScan  # noqa: E402
from ami.graph_nodes import Map, PickN  # noqa: E402
from ami.graphkit_wrapper import Graph  # noqa: E402
from ami.local import build_parser, run_ami  # noqa: E402
from ami.multiproc import check_mp_start_method  # noqa: E402

psanatest = pytest.mark.skipif(psana is None or hasattr(psana, "_psana"), reason="psana not avaliable")


psana1test = pytest.mark.skipif(psana is None or not hasattr(psana, "_psana"), reason="psana1 not avaliable")


epicstest = pytest.mark.skipif(p4p is None, reason="p4p not avaliable")


pyarrowtest = pytest.mark.skipif(pa is None, reason="pyarrow not avaliable")


hdf5test = pytest.mark.skipif(h5py is None, reason="h5py not avaliable")


@pytest.fixture(scope="session")
def ipc_dir(tmpdir_factory):
    if sys.platform == "darwin":
        src_path = tmpdir_factory.mktemp("ipc", False)
        with tempfile.TemporaryDirectory(dir="/tmp") as short_tmp:
            dst_path = os.path.join(short_tmp, "ipc")
            os.symlink(src_path, dst_path)
            yield dst_path
    else:
        yield tmpdir_factory.mktemp("ipc", False)


@pytest.fixture(scope="function")
def complex_graph_file(tmpdir, qtbot):
    graph = Graph(name="graph")

    def roi(cspad):
        return cspad[:100, :100]

    graph.add(Map(name="Roi", inputs=["cspad"], outputs=["roi"], func=roi))

    graph.add(Map(name="Sum", inputs=["roi"], outputs=["sum"], func=np.sum))

    def filter_on(laser, sum0):
        if laser:
            return sum0

    graph.add(
        Map(
            name="FilterOn",
            inputs=["laser", "sum"],
            outputs=["laseron"],
            func=filter_on,
        )
    )

    binningOn = MeanVsScan("BinningOn")
    nodes = binningOn.to_operation(
        inputs={"Bin": "delta_t", "Value": "laseron"},
        outputs=["laseron_bin", "laseron_value"],
    )
    graph.add(nodes)

    def filter_off(laser, sum0):
        if not laser:
            return sum0

    graph.add(
        Map(
            name="FilterOff",
            inputs=["laser", "sum"],
            outputs=["laseroff"],
            func=filter_off,
        )
    )

    binningOff = MeanVsScan("BinningOff")
    nodes = binningOff.to_operation(
        {"Bin": "delta_t", "Value": "laseroff"},
        outputs=["laseroff_bin", "laseroff_value"],
    )
    graph.add(nodes)

    fname = tmpdir.mkdir("complex_graph").join("complex_graph.dill")

    with open(fname, "wb") as fd:
        dill.dump(graph, fd)
    return fname


@pytest.fixture(scope="session")
def psana_graph(tmpdir_factory):
    graph = Graph(name="graph")
    graph.add(PickN(name="picker", inputs=["xppcspad:raw:image"], outputs=["picked"]))
    fname = tmpdir_factory.mktemp("psana_graph", False).join("psana_graph.dill")
    with open(fname, "wb") as fd:
        dill.dump(graph, fd)
    return fname


@pytest.fixture(scope="session")
def xtcwriter(tmpdir_factory):
    if shutil.which("xtcwriter") is not None:
        fname = tmpdir_factory.mktemp("xtcs", False).join("data.xtc2")
        p = subprocess.run(["xtcwriter", "-f", fname, "-n", "25"], stdout=subprocess.PIPE)
        if p.returncode == 0:
            return fname


@pytest.fixture(scope="session")
def hdf5writer(tmpdir_factory):
    fname = tmpdir_factory.mktemp("h5s", False).join("data.h5")
    with h5py.File(fname, "w") as f:
        f.create_dataset("gasdet", data=np.linspace(0.0, 5.0, 10))
        f.create_dataset("ec", data=np.arange(10))
        f.create_dataset("camera/image", data=np.arange(160).reshape((10, 4, 4)))
        f.create_dataset("camera/raw", data=np.arange(160).reshape((10, 4, 2, 2)))
    return fname


@pytest.fixture(scope="session")
def psana1_testdata():
    return pathlib.Path("/sdf/data/lcls/ds")


@pytest.fixture(scope="function")
def psana1_xtc(request, psana1_testdata):
    directory, filename = request.param
    # calibDir = psana1_testdata / 'multifile' / directory / 'calib'
    # do we want to keep a special dir or use the xpptut15?
    calibDir = psana1_testdata / directory / "calib"
    psana.setOption("psana.calib-dir", calibDir)
    return psana1_testdata / directory / "xtc" / filename


@pytest.fixture(scope="session")
def workerjson(tmpdir_factory, xtcwriter):
    """
    Universal worker configuration with auto-scanned and default sources.

    Sources are merged from two places:
    1. Default sources for core tests (baseline configuration)
    2. Auto-scanned from all .fc files in tests/graphs/ and examples/

    Auto-scanned sources take precedence over defaults if names conflict.

    This ensures:
    - Core tests always have required sources (explicit defaults)
    - New .fc files automatically work (zero maintenance via auto-scan)
    - Easy to see baseline configuration (default_sources dict)
    """
    from pathlib import Path

    from ami.fc_to_worker import extract_sources_from_fc

    # Default/baseline sources for core tests
    default_sources = {
        # Sources for test_complex_graph (also in examples/complex_example.fc)
        "cspad": {"dtype": "Image", "pedestal": 5, "width": 1, "shape": [512, 512]},
        "laser": {"dtype": "Scalar", "range": [0, 2], "integer": True, "binary": True},
        "delta_t": {"dtype": "Scalar", "range": [0, 10], "integer": True},
        # Sources for test_psana_graph (psana-specific, not in any .fc)
        "xppcspad:raw:image": {
            "dtype": "Image",
            "pedestal": 5,
            "width": 1,
            "shape": [512, 512],
        },
    }

    # Auto-scan all .fc files
    fc_files = []

    tests_graphs = Path("tests/graphs")
    if tests_graphs.exists():
        fc_files.extend(tests_graphs.glob("*.fc"))

    examples_dir = Path("examples")
    if examples_dir.exists():
        fc_files.extend(examples_dir.glob("*.fc"))

    # Extract sources from .fc files
    scanned_sources = {}
    for fc_file in fc_files:
        try:
            sources = extract_sources_from_fc(str(fc_file))
            scanned_sources.update(sources)
        except Exception as e:
            print(f"Warning: Could not scan {fc_file}: {e}")

    # Merge: defaults first, then overlay scanned sources
    all_sources = {**default_sources, **scanned_sources}

    # Log summary
    num_files = len(fc_files)
    num_scanned = len(scanned_sources)
    num_default = len(default_sources)
    num_total = len(all_sources)
    print(
        f"Universal worker config: {num_default} default + "
        f"{num_scanned} scanned from {num_files} .fc files = {num_total} total"
    )

    cfg = {
        "interval": 0.01,
        "init_time": 0.1,
        "bound": 100,
        "repeat": True,
        "files": "data.xtc2" if xtcwriter is None else str(xtcwriter),
        "config": all_sources,
    }

    fname = tmpdir_factory.mktemp("worker_config", False).join("worker.json")
    with open(fname, "w") as fd:
        json.dump(cfg, fd)
    return fname


@pytest.fixture(scope="function")
def complex_graph(complex_graph_file):
    with open(complex_graph_file, "rb") as fd:
        return dill.load(fd)


@pytest.fixture(scope="session")
def ami_backend(request, workerjson, ipc_dir):
    """
    Start a single, session-scoped AMI backend (worker, collector, manager)
    for all GUI tests to share. This runs once at the beginning of the test
    session and is torn down at the end.
    """

    try:
        from pytest_cov.embed import cleanup_on_sigterm

        cleanup_on_sigterm()
    except ImportError:
        pass

    parser = build_parser()
    args = parser.parse_args(["-n", "1", "-b", "10", "-i", str(ipc_dir), "--headless", f"static://{workerjson}"])

    queue = mp.Queue()
    ami_proc = mp.Process(name="ami_backend", target=run_ami, args=(args, queue))
    ami_proc.start()

    # Create the graphmgr address object
    comm_addr = "ipc://%s/comm" % ipc_dir
    view_addr = "ipc://%s/view" % ipc_dir
    graphinfo_addr = "ipc://%s/info" % ipc_dir
    export_addr = "ipc://%s/export" % ipc_dir
    graphmgr = GraphMgrAddress("graph", comm_addr, view_addr, graphinfo_addr, export_addr)

    # Wait for the backend to be ready
    try:
        with GraphCommHandler(graphmgr.name, graphmgr.comm) as comm:
            for _ in range(50):  # 5 second timeout
                if comm.sources:
                    break
                time.sleep(0.1)
            else:
                pytest.fail("Timeout waiting for AMI backend to start.")
    except Exception as e:
        # Clean up if startup fails
        queue.put(None)
        ami_proc.join(2)
        if ami_proc.is_alive():
            ami_proc.terminate()
            ami_proc.join()
        pytest.fail(f"Failed to start AMI backend: {e}")

    # Finalizer to clean up the process at the end of the session
    def finalizer():
        queue.put(None)
        ami_proc.join(2)
        if ami_proc.is_alive():
            ami_proc.terminate()
            ami_proc.join()

    request.addfinalizer(finalizer)

    yield graphmgr


@pytest.fixture(scope="function")
def start_ami(request, workerjson, ami_backend, ipc_dir):
    """
    Smart routing fixture for AMI backend.
    - 'static' param: Uses session-scoped ami_backend (fast, shared)
    - 'psana' param: Creates function-scoped backend (slower, isolated)
    """
    data_source = request.param if hasattr(request, "param") else "static"

    if data_source == "static":
        # Use existing session-scoped backend (IPC)
        with GraphCommHandler(ami_backend.name, ami_backend.comm) as comm_handler:
            yield comm_handler
        return

    elif data_source == "psana":
        # Create function-scoped psana backend (IPC)
        try:
            from pytest_cov.embed import cleanup_on_sigterm

            cleanup_on_sigterm()
        except ImportError:
            pass

        # Create temporary IPC directory for this test
        psana_ipc_dir = tempfile.mkdtemp(prefix="ami_psana_")

        parser = build_parser()
        args = parser.parse_args(["-n", "1", "-b", "10", "-i", psana_ipc_dir, "--headless", f"psana://{workerjson}"])

        queue = mp.Queue()
        ami = mp.Process(name="ami_psana", target=run_ami, args=(args, queue))
        ami.start()

        try:
            comm_addr = "ipc://%s/comm" % psana_ipc_dir
            with GraphCommHandler(args.graph_name, comm_addr) as comm_handler:
                # Wait for backend to be ready. Unlike the static backend, this one
                # imports psana, which starts MPI, and looks up calibration constants
                # for each detector over the network (LCLS_CALIB_HTTP) -- slower and
                # more variable than the static backend's local-only startup, so give
                # it longer than the 5s static wait.
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if comm_handler.sources:
                        break
                    if not ami.is_alive():
                        pytest.fail(f"psana backend exited early with code {ami.exitcode}.")
                    time.sleep(0.1)
                else:
                    pytest.fail("Timeout waiting for psana backend to start.")

                yield comm_handler
        except Exception as e:
            print(f"Psana backend failed: {e}")
            yield None
        finally:
            queue.put(None)
            ami.join(2)
            if ami.is_alive():
                ami.terminate()
                ami.join(1)

            # Clean up IPC directory
            try:
                shutil.rmtree(psana_ipc_dir)
            except Exception:
                pass

            if ami.exitcode not in (0, -signal.SIGTERM, None):
                print("AMI psana backend exited with non-zero status code: %d" % ami.exitcode)
    else:
        pytest.fail(f"Unknown data source: {data_source}")


def pytest_configure(config):
    """Python's cyclic garbage collector only runs where the fixtures below call it, never by itself.

    PySide6 can crash (segfault or abort) when the collector frees the garbage of closed nodes while a
    QGraphicsObject is being constructed; test_amicli.py::test_describe_class_matches_real_instantiation, which
    builds and closes about 90 nodes in a loop, hits it whenever a collection happens to start inside one of
    those constructors.  Which earlier test makes that happen only depends on how many objects were allocated
    before (the collector runs on allocation counts), so it came and went with unrelated changes to the tests.
    See KB-16 in .opencode/plans/gui-core-extraction/research/known-bugs.md.
    """
    gc.disable()


@pytest.fixture(autouse=True)
def _collect_garbage_after_each_test():
    yield
    # With the collector off, everything the test allocated is still young, so this frees all of its garbage
    # at little cost (a full collection takes about 0.3 s here because of the large heap: psana, scipy, ...).
    gc.collect(1)


@pytest.fixture(autouse=True, scope="module")
def _collect_all_garbage_after_each_module():
    yield
    gc.collect()


@pytest.fixture(autouse=True)
def _no_user_stylesheet():
    """Run every test with an empty stylesheet, whatever ~/.config/ami/stylesheet.json says.

    Editors.STYLE is loaded at import and shared by name across several modules, so it is emptied
    in place and restored afterwards rather than rebound.
    """
    from ami.flowchart.library.Editors import STYLE

    saved = dict(STYLE)
    STYLE.clear()
    yield
    STYLE.clear()
    STYLE.update(saved)


class QEventLoopPolicy(asyncio.DefaultEventLoopPolicy):
    """Custom event loop policy that creates QEventLoop instances."""

    def __init__(self, qapp):
        super().__init__()
        self.qapp = qapp

    def new_event_loop(self):
        return QEventLoop(self.qapp)


@pytest.fixture(scope="session")
def event_loop_policy(qapp):
    """
    Provide a custom event loop policy that creates QEventLoop instances.
    This is the recommended way to integrate qasync with pytest-asyncio.
    """
    return QEventLoopPolicy(qapp)


@pytest.fixture(scope="function")
def qevent_loop(qapp):
    """
    Create a fresh QEventLoop for each test function.
    For backward compatibility with tests that explicitly request qevent_loop.
    """
    loop = QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    yield loop

    # Clean up: disable socket notifiers
    try:
        for notifier in itertools.chain(
            loop._read_notifiers.values() if loop._read_notifiers is not None else [],
            loop._write_notifiers.values() if loop._write_notifiers is not None else [],
        ):
            notifier.setEnabled(False)
    except Exception:
        pass


# fix the mp start method for platforms that need it
check_mp_start_method()


@pytest.fixture(scope="function")
def broker(ami_backend):
    """
    Create a MessageBroker that runs in a background thread.
    This connects to the session-scoped AMI backend.

    Cleanup:
    - Properly cancels and awaits all async tasks to suppress warnings
    - Uses asyncio.gather with return_exceptions=True for graceful shutdown
    - See: https://docs.python.org/3/library/asyncio-task.html#asyncio.Task.cancel
    """
    try:
        from pytest_cov.embed import cleanup_on_sigterm

        cleanup_on_sigterm()
    except ImportError:
        pass

    import threading

    from ami.client.flowchart import MessageBroker

    # Create a temporary directory for the broker's IPC sockets
    ipcdir = tempfile.mkdtemp()

    # Create the MessageBroker instance in headless mode (no popup windows in tests)
    # Disable prometheus metrics in tests by not passing prometheus_port
    mb = MessageBroker(ami_backend, "", ipcdir=ipcdir, prometheus_port=None, headless=True)

    # Create a new event loop for the broker thread
    broker_loop = asyncio.new_event_loop()

    # Variable to track if the broker is running
    broker_running = threading.Event()

    # Run the broker in a background thread with its own event loop
    broker_exception = None

    def run_broker():
        nonlocal broker_exception
        asyncio.set_event_loop(broker_loop)
        broker_running.set()  # Signal that the broker has started
        try:
            broker_loop.run_until_complete(mb.run())
        except (asyncio.CancelledError, RuntimeError):
            pass  # Expected when we cancel the broker or stop the loop
        except Exception as e:
            broker_exception = e

    broker_thread = threading.Thread(target=run_broker, daemon=True)
    broker_thread.start()

    # Wait for the broker to start
    broker_running.wait(timeout=2)
    time.sleep(0.1)  # Give it a moment to bind sockets

    yield mb

    # Cleanup: Stop the broker gracefully
    # IMPORTANT: Must properly cancel and await tasks to suppress Python warnings
    # about "Task was destroyed but it is pending!"
    try:
        # Cancel and await all broker tasks properly
        # This function runs in the broker's event loop and ensures tasks are cancelled
        # and awaited before stopping the loop
        async def cancel_all_tasks():
            current = asyncio.current_task()
            tasks = [t for t in asyncio.all_tasks(broker_loop) if t is not current and not t.done()]
            for task in tasks:
                task.cancel()
            # Gather with return_exceptions=True to suppress CancelledError exceptions
            # and ensure all tasks are properly awaited
            await asyncio.gather(*tasks, return_exceptions=True)
            # broker_loop.stop()

        # Schedule the cancellation and wait for it to complete
        # This properly awaits all tasks instead of guessing with sleep()
        # (cancelling mb.run() ends run_until_complete and stops the loop, so this future usually never
        # resolves: wait for the thread, which ends as soon as the loop stops, not for the future)
        asyncio.run_coroutine_threadsafe(cancel_all_tasks(), broker_loop)

        # Wait for the thread to finish (with timeout)
        broker_thread.join(timeout=2)
    except Exception:
        pass
    finally:
        # Close the event loop if not already closed
        if not broker_loop.is_closed():
            try:
                broker_loop.run_until_complete(asyncio.sleep(0))
            except Exception:
                pass

            # broker_loop.close()
        # Close the broker and clean up ZMQ resources
        mb.close()

        if not broker_loop.is_closed():
            broker_loop.close()

        # Clean up the temporary directory
        try:
            shutil.rmtree(ipcdir)
        except Exception:
            pass

    if broker_exception is not None:
        pytest.fail(f"Broker thread raised exception: {broker_exception}")


@pytest.fixture(scope="module")
def dmypy():
    dmypy_file = tempfile.NamedTemporaryFile(mode="w", delete=False)
    os.environ["DMYPY_STATUS_FILE"] = dmypy_file.name
    subprocess.run(["dmypy", "--status-file", dmypy_file.name, "start"])

    yield

    try:
        proc = subprocess.run(["dmypy", "--status-file", dmypy_file.name, "stop"])
        proc.check_returncode()
    except subprocess.CalledProcessError:
        subprocess.run(["dmypy", "--status-file", dmypy_file.name, "kill"])


@pytest_asyncio.fixture(scope="function")
async def flowchart(request, ami_backend, broker, dmypy):
    """
    Creates a new Flowchart instance for each test, connected to the
    session-scoped AMI backend.
    """
    try:
        from pytest_cov.embed import cleanup_on_sigterm

        cleanup_on_sigterm()
    except ImportError:
        pass

    from ami.flowchart.Flowchart import Flowchart

    os.makedirs(os.path.expanduser("~/.cache/ami/"), exist_ok=True)

    # Create a new flowchart instance connected to the persistent backend
    fc = Flowchart(
        broker_addr=broker.broker_sub_addr,
        graphmgr_addr=ami_backend,
        checkpoint_addr=broker.checkpoint_pub_addr,
    )

    await fc.updateSources(init=True)

    yield (fc, broker)

    # Cleanup: unregister Prometheus metrics if widget was created
    try:
        import prometheus_client as pc

        if fc._widget is not None:
            # Unregister prometheus metrics to avoid "Duplicated timeseries" errors
            try:
                pc.REGISTRY.unregister(fc._widget.graph_info)
            except Exception:
                pass
            try:
                pc.REGISTRY.unregister(fc._widget.graph_version)
            except Exception:
                pass
    except Exception as e:
        print(f"Warning: Failed to unregister prometheus metrics: {e}")

    # Close the flowchart after the test completes
    fc.close()


async def wait_until(condition, timeout=5.0, interval=0.01, message=None):
    """Poll ``condition()`` until it is truthy, yielding to the event loop between polls.

    Replaces fixed ``await asyncio.sleep(...)`` calls that wait for an ``@asyncSlot`` handler of the Flowchart
    (``nodeTermConnected``, ...) to update the graph.  Fails the test if the condition does not become true
    within ``timeout`` seconds.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not condition():
        if loop.time() >= deadline:
            pytest.fail(message or f"Timed out after {timeout}s waiting for {condition!r}")
        await asyncio.sleep(interval)


async def settle(timeout=5.0, interval=0.01):
    """Yield to the event loop until no other asyncio task is pending, for at most ``timeout`` seconds.

    For tests that only need the coroutines scheduled by earlier calls (``@asyncSlot`` handlers, ``ensure_future``)
    to finish.  The flowchart fixture keeps no long-lived task on the test's loop (the broker runs on its own
    loop in another thread), so the set normally drains within a few iterations.  A task that never finishes
    cannot hang the test: this returns after ``timeout`` and the assertions that follow decide the outcome.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    await asyncio.sleep(0)  # let tasks that were just scheduled start, so they show up in all_tasks()
    current = asyncio.current_task()
    while loop.time() < deadline:
        if not any(t is not current and not t.done() for t in asyncio.all_tasks()):
            return
        await asyncio.sleep(interval)
