#include "SequentialRunner.hpp"

namespace wildfire {

void SequentialRunner::run(
    FireState& fire,
    std::size_t steps
) const {
    for (std::size_t step = 0;
         step < steps; ++step) {

        model_.step(fire);
    }
}

} // namespace wildfire
