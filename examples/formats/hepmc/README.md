# HepMC IO

Count HepMC ASCII events and select a named weight for streaming statistics.

The V2 adapter spec uses paths relative to this directory. Use a fresh copy for template edits.

Read events alone or select a weight with weight_name. The nominal mapping contains name, sum, sum_squared, min and max. Counts are checked against ASCII 2 or 3 records. Plain text and .gz inputs are supported. No additional dependency is required.
