    // A second expedition on the original clock, after the courier returns.
    // The party takes the western ascent; the stream is not the H5 bridge.
    if(!p.goWest())return stop('west-open');
    if(!recoverParty())return;
    retrieve(false);
