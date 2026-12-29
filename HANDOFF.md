# Handoff — ABDRSYS1M

- **Archetype:** `dedicated_synth` (`SynthFactory.cmake` + lock-free `std::atomic` parameter store + `SpscQueue` + `Tier1Gate`)
- **Contract:** `ABDShared/Contracts/roland_system1m_parameter_spec.json` (`73` CDD v2.0 parameters) + `ABDShared/Contracts/roland_system1m.json`
- **Factory Seed:** `Tests/fixtures/Roland_System1m.abdbank` & `ABDFactoryBanks/light/ABDRSYS1M/Roland_System1m.abdbank`
- **Next:** Maintain parity against 96 kHz offline corpus and live `SYSTEM-1m` USB MIDI/Audio hardware.
