#pragma once

#include <cstddef>

#include "FireState.hpp"
#include "SpreadModel.hpp"

namespace wildfire {

class SequentialRunner {
public:
    void run(
        FireState& fire,
        std::size_t steps
    ) const;

private:
    SpreadModel model_;
};

} // namespace wildfire
