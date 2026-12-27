    const tapes = [];
    this.#unpack = () => {
      for (const { from, cycle, pairs } of tapes) {
        if (this.#events[from]) continue;
        replayEvents(this.#events, from, cycle, pairs);
      }
    };
    registerClock(this, {
      details: () => [this.#now, this.#events.length, [...this.#counts], this.#nativeLane.idleDetails()],
      peek: () => {
        if (
          this.#closed ||
          this.#busy ||
          this.#active.size ||
          this.#faults.length ||
          !this.#nativeLane ||
          this.#turnAuthority.closingAt() !== Infinity
        )
          return null;
        const read = this.#nativeLane.idleRead();
        if (!read) return null;
        return {
          ...read,
          stops: [
            ...read.stops,
            this.#deadline.at,
            ...this.#turnQueue.map((r) => r.at),
            ...this.#world.map((r) => r.at),
          ],
          records: this.#events.length,
        };
      },
      tail: () => this.#events.slice(-184),
      commit: (end, cycle, h, pairs) =>
        this.#write(() => {
          const lane = this.#nativeLane,
            now = this.#now;
          requireThat(
            lane &&
              end - now === 12 * pairs &&
              pairs > 0 &&
              end < this.#deadline.at &&
              lane.due === now + 1 &&
              this.#world.every((r) => r.at > end) &&
              this.#turnQueue.every((r) => r.at > end),
            'bad idle clock',
          );
          // Native boundaries in this encounter cover all six clock seconds.
          for (let s = now + 1; s <= end; s++) this.#clockTo(s);
          lane.idleShift(now, end - now);
          tapes.push({ from: this.#events.length, cycle, pairs });
          this.#events.length += cycle.length * pairs;
          const history = lane.idleLog();
          for (let i = 1; i <= pairs; i++)
            for (const move of h) history.push({ ...move, at: move.at + 12 * i });
          for (const [tag, n] of [
            ['world', 28],
            ['native-step', 64],
          ])
            this.#counts.set(tag, this.#counts.get(tag) + pairs * n);
        }),
    });
