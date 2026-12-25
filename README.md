# Consistent Hashing Production Failure Modes

Reproducible experiment repository for the ProdRescue Engineering Research article:

[Why Consistent Hashing Fails in Production: Hot-Key Skew, Node Churn, and Ring Memory at Scale](https://devrimozcay.medium.com/why-consistent-hashing-fails-in-production-hot-key-skew-node-churn-and-ring-memory-at-scale-0232052fbc40)

The code here is the simulation and the compiled Go microbenchmarks behind that article. The Python outputs in results/ were regenerated from this modular layout and match the original published run byte for byte. Go lookup timings are wall-clock measurements on one machine, so a re-run moves by small amounts. Both the original benchmark log and the re-run are stored.

## What is measured

Four regimes, all with fixed seeds.

1. **Regime A: uniform keys.** 100,000 keys across N = 32, 64, 128 nodes. Compares a classic ring with 1 virtual node, rings with 50, 160, and 500 virtual nodes, Rendezvous (HRW), Jump Consistent Hash, and Maglev (M = 65537). Reports coefficient of variation and max/average load.
2. **Regime B: Zipfian hot-key skew.** 256,000 requests over a 10,000-key catalog, N = 64, Zipf exponents 0.0, 0.70, 0.99, 1.20. Stateless routers are compared with bounded-load consistent hashing at capacity factor c = 1.25.
3. **Regime C: bounded-load sensitivity.** At alpha = 0.99, N = 64, and 1,280 in-flight requests per epoch, c is swept across 1.05, 1.10, 1.25, 1.50, 2.00 and an unbounded baseline. Each node has a finite LRU cache of 128 items. Reports spillover, probe-chain length, and local cache hit rate.
4. **Regime D: node churn.** Removes mid-cluster node-017 and tail node-063 from N = 64 and measures the fraction of 100,000 keys that change owner, against the theoretical 1/64 = 1.5625%.

The Go benchmarks measure lookup latency, allocations, and table build cost for N = 64 and N = 512.

## Environment

Captured on the machine that produced the stored results. See results/environment.json.

| Item | Value |
| --- | --- |
| OS | Debian GNU/Linux 13 (trixie), kernel 6.12.115+, x86_64 |
| CPU | Intel(R) Xeon(R) Processor, 8 logical CPUs |
| Memory | 15.6 GiB |
| Go | go1.27.3 linux/amd64 |
| Python | 3.13.5 |
| NumPy | 2.5.5 |
| Matplotlib | 3.11.2 |

Lookup latencies below are specific to this CPU, operating system, and Go toolchain. They are not universal constants. The capacity factors 1.25 and 1.50 are workload-dependent starting points from this simulation, not production standards.

## Key results from the stored run

Python simulation, identical to the original published files:

| Observation | Value |
| --- | --- |
| Regime A, N = 64, Ketama 160 vnodes, CV | 8.58% |
| Regime A, N = 64, Maglev, CV | 2.20% |
| Regime B, alpha = 1.20, Ring 160 vnodes, max/avg | 13.9175x |
| Regime B, alpha = 1.20, bounded-load c = 1.25, max/avg | 1.28x |
| Regime B, alpha = 1.20, bounded-load spillover | 50.96% |
| Regime D, Jump Hash, mid-node removal | 73.638% remapped |
| Regime D, Jump Hash, tail-node removal | 1.531% remapped |

Go lookup re-run stored in results/go_bench.txt:

| Algorithm | N = 64 | N = 512 |
| --- | --- | --- |
| Maglev (M = 65537) | 3.172 ns/op | 3.138 ns/op |
| Ketama ring (160 vnodes) | 20.48 ns/op | 29.95 ns/op |
| Bounded-load ring, fast path | 21.44 ns/op | 29.65 ns/op |
| Jump Consistent Hash | 36.88 ns/op | 50.97 ns/op |
| Rendezvous (HRW) | 165.6 ns/op | 911.2 ns/op |

The original published benchmark log is results/original_published_run/go_bench.txt. In that run Maglev was 3.136 ns/op at both N = 64 and N = 512, which the article rounds to 3.14 ns/op. The re-run is 3.172 ns/op at N = 64 and 3.138 ns/op at N = 512. The ranking is unchanged. The absolute nanoseconds moved because this is a timing benchmark.

The bounded-load lookup benchmark does not increment the load counters. It measures the uncontended fast path, where the preferred node is still under the cap.

## Memory layout

A packed ring entry of an 8-byte hash plus a 2-byte node index is 10 bytes. The Go ring entry struct in this repository is a uint64 plus a uint16. unsafe.Sizeof on this toolchain reports 16 bytes because of alignment. Theoretical packed memory and language-runtime struct size are different quantities.

## Concurrency safety

The Python bounded-load path and RingRouter.LookupBounded are single-threaded references. They check whether loads[owner] is below cap and leave the increment to the caller. If two goroutines share the same load slice, both can observe a value below the cap and both can select that backend. That is a check-then-act race, and the bound can be exceeded.

go/bounded_atomic.go adds AtomicBoundedRing. Reserve loads the current count, skips the owner when the count is already at the cap, and otherwise compare-and-swaps the count from cur to cur+1. A failed CAS retries the same owner. A successful CAS is the reservation. TestAtomicBoundedRingNeverExceedsCap runs 32 goroutines and checks that no backend exceeds the cap and that the accepted reservations equal the sum of the counters. The race detector is part of the test command below.

The Python simulation assigns requests sequentially inside each epoch, so its published bounded-load numbers are the single-threaded reference, not a concurrent load-balancer measurement.

## Layout

    python/                 modular simulation package, CLI, and unit tests
      chlab/hashes.py       ring, rendezvous, jump hash, Maglev
      chlab/regimes.py      regimes A through D
      chlab/cli.py          command line runner
      simulate.py           thin entry point
      tests/                unittest suite, including a byte-for-byte result check
    go/                     Ketama ring, HRW, Jump Hash, Maglev, bounded-load reference, CAS reservation
    scripts/generate_charts.py
    results/                raw JSON, CSV, benchmark logs, test logs, environment metadata
    results/original_published_run/
    charts/                 PNG charts generated from results/

## Reproduce

From the repository root:

    python3 -m pip install -r python/requirements.txt

    # Simulation. Writes results.json and regime CSV files into results/.
    python3 python/simulate.py --out results

    # Python tests, including comparison with results/original_published_run.
    python3 -m unittest discover -s python/tests -v

    # Go tests with the race detector.
    cd go
    go test -race -count=1 -v ./...

    # Go benchmarks.
    go test -bench=. -benchmem -benchtime=500ms ./...
    cd ..

    # Charts from the files in results/.
    python3 scripts/generate_charts.py --results results --out charts

pytest is not required. The suite uses the standard library unittest runner.

## Charts

![Regime A](charts/regime_a_uniform_cv.png)

![Regime B](charts/regime_b_zipf_max_to_avg.png)

![Regime C](charts/regime_c_bounded_sensitivity.png)

![Regime D](charts/regime_d_node_churn.png)

![Go lookup latency](charts/go_lookup_latency.png)

## Future ProdRescue AI SaaS lab

The package boundaries are intentional. python/chlab exposes the routers and run_all, and the Go package exposes each router plus the atomic reservation API. A later interactive lab can call the same modules with a chosen node count, Zipf exponent, capacity factor, and failure position, then render the returned tables. No lab UI is included here.

## License

MIT. See [LICENSE](LICENSE).
