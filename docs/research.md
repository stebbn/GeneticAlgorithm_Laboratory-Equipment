# Research methodology

The decoder takes a permutation of request IDs. It chooses the earliest available compatible machine, breaking availability ties by machine ID. If the job and its full buffer cannot finish within the operating day, the decoder skips it and tries the next request. Standard FCFS has no buffer. Buffered FCFS and the GA reserve `round(overrun_probability * estimated_duration * 0.25)` minutes of buffer.
