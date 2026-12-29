# MG5Banner IO

Read MGRunCard settings and MGGenerationInfo from a MadGraph banner.

The V2 adapter spec uses paths relative to this directory. Use a fresh copy for template edits.

The iseed field comes from MGRunCard. The nevents and cross_section_pb fields come from MGGenerationInfo. The requested event count is available under run.nevents. No unit conversion is inferred. No additional dependency is required.
