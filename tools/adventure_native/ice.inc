        // Only the registered one-attack Ice Knife prefix may set j[14].
        // The save packet keeps the normal target, reactions and save masks.
        if(j[14]){
            u32 roll=1u+(u32)(((u64)step_base(&rng)*20u)>>32);
            u32 other=1u+(u32)(((u64)step_base(&rng)*20u)>>32);
            if(other>roll)roll=other;
            if(roll>=8u){
                u32 offset=roll==20u?j[15]:j[14]-1u, size=roll==20u?21u:11u;
                u64 draw=(u64)step_base(&rng)*size;
                u32 slot=(u32)(draw>>32),frac=(u32)draw;
                GLOBAL const u32 *pick=tables+3*(offset+slot);
                damage[0]=(pick[1]||frac<pick[0])?slot:pick[2];
            }
        }
