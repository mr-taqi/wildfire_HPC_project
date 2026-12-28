#include "HaloExchange.hpp"

#include <limits>
#include <stdexcept>

namespace wildfire {

namespace {

void checkMPI(int result) {

    if (result != MPI_SUCCESS) {

        throw std::runtime_error(
            "MPI communication failed"
        );
    }
}

template<typename T>
HaloRows<T> exchangeRows(
    const std::vector<T>& owned,
    const RowPartition& partition,
    MPI_Comm communicator,
    int upper,
    int lower,
    int columns,
    MPI_Datatype datatype,
    T boundary_value,
    int tag
) {

    if (owned.size() != partition.localCells()) {

        throw std::invalid_argument(
            "Incorrect owned cell count"
        );
    }

    HaloRows<T> halos{

        std::vector<T>(
            partition.columns,
            boundary_value
        ),

        std::vector<T>(
            partition.columns,
            boundary_value
        )
    };

    const T* first_row = owned.data();

    const T* last_row =
        owned.data()
        + (partition.local_rows - 1)
            * partition.columns;

    // Send first owned row upward.
    // Receive lower neighbour's first row.

    checkMPI(

        MPI_Sendrecv(

            first_row,
            columns,
            datatype,
            upper,
            tag,

            halos.lower.data(),
            columns,
            datatype,
            lower,
            tag,

            communicator,
            MPI_STATUS_IGNORE
        )
    );

    // Send last owned row downward.
    // Receive upper neighbour's last row.

    checkMPI(

        MPI_Sendrecv(

            last_row,
            columns,
            datatype,
            lower,
            tag + 1,

            halos.upper.data(),
            columns,
            datatype,
            upper,
            tag + 1,

            communicator,
            MPI_STATUS_IGNORE
        )
    );

    return halos;
}

} // namespace

HaloExchange::HaloExchange(
    RowPartition partition,
    MPI_Comm communicator
)
    : partition_(partition),
      communicator_(communicator),
      upper_(MPI_PROC_NULL),
      lower_(MPI_PROC_NULL),
      columns_(0)
{

    int rank = 0;
    int size = 0;

    checkMPI(
        MPI_Comm_rank(communicator_, &rank)
    );

    checkMPI(
        MPI_Comm_size(communicator_, &size)
    );

    const auto expected = decomposeRows(

        partition_.global_rows,
        partition_.columns,
        size,
        rank
    );

    if (
        partition_.rank != rank ||
        partition_.processes != size ||
        partition_.first_row != expected.first_row ||
        partition_.local_rows != expected.local_rows
    ) {

        throw std::invalid_argument(
            "Partition and communicator mismatch"
        );
    }

    if (
        partition_.columns >
        static_cast<std::size_t>(
            std::numeric_limits<int>::max()
        )
    ) {

        throw std::overflow_error(
            "Halo exceeds MPI count range"
        );
    }

    columns_ = static_cast<int>(
        partition_.columns
    );

    if (partition_.hasUpperNeighbour()) {

        upper_ = rank - 1;
    }

    if (partition_.hasLowerNeighbour()) {

        lower_ = rank + 1;
    }
}

HaloRows<std::uint8_t> HaloExchange::exchange(
    const std::vector<std::uint8_t>& owned,
    std::uint8_t boundary_value
) const {

    return exchangeRows(

        owned,
        partition_,
        communicator_,
        upper_,
        lower_,
        columns_,
        MPI_UINT8_T,
        boundary_value,
        100
    );
}

HaloRows<double> HaloExchange::exchange(
    const std::vector<double>& owned,
    double boundary_value
) const {

    return exchangeRows(

        owned,
        partition_,
        communicator_,
        upper_,
        lower_,
        columns_,
        MPI_DOUBLE,
        boundary_value,
        200
    );
}

} // namespace wildfire
