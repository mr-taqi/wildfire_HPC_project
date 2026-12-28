#pragma once

#include "DomainDecomposition.hpp"

#include <mpi.h>

#include <cstdint>
#include <vector>

namespace wildfire {

template<typename T>
struct HaloRows {

    std::vector<T> upper;
    std::vector<T> lower;
};

class HaloExchange {

public:

    HaloExchange(
        RowPartition partition,
        MPI_Comm communicator
    );

    HaloRows<std::uint8_t> exchange(
        const std::vector<std::uint8_t>& owned,
        std::uint8_t boundary_value
    ) const;

    HaloRows<double> exchange(
        const std::vector<double>& owned,
        double boundary_value
    ) const;

private:

    RowPartition partition_;

    MPI_Comm communicator_;

    int upper_;
    int lower_;

    int columns_;
};

} // namespace wildfire
