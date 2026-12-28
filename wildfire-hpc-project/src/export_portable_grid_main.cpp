#include "PortableGrid.hpp"
#include "GeoInitialization.hpp"
#include "GeoRaster.hpp"
#include "HistoricalIgnition.hpp"

#include <fstream>
#include <iostream>
#include <stdexcept>

using namespace wildfire;

int main(int argc, char** argv) {

    if (argc != 6) {

        std::cerr

            << "Usage: wildfire_export_portable_grid "

            << "<fuel> <domain> <elevation> "

            << "<ignitions.csv> <output.bin>\n";

        return 1;
    }

    try {

        const auto fuel = readByteRaster(argv[1]);

        const auto domain = readByteRaster(argv[2]);

        const auto elevation = readInt16Raster(argv[3]);

        auto geography =
            initializeGeographicalEnvironment(
                fuel,
                domain,
                elevation
            );

        const auto ignitions =
            loadHistoricalIgnitions(argv[4]);

        portableRequire(
            !ignitions.empty(),
            "No historical ignitions"
        );

        initializeHistoricalIgnitions(
            geography.fire,
            ignitions
        );

        const auto& grid =
            geography.fire.current();

        const PortableGridHeader header{

            grid.rows(),
            grid.cols(),

            geography.pixel_width,
            geography.pixel_height
        };

        portableRequire(
            geography.environment.size() == grid.size(),
            "Geographical environment size mismatch"
        );

        std::ifstream existing(
            argv[5],
            std::ios::binary
        );

        portableRequire(
            !existing.good(),
            "Refusing to overwrite existing portable grid"
        );

        std::ofstream output(
            argv[5],
            std::ios::binary
        );

        portableRequire(
            output.is_open(),
            "Cannot create portable grid"
        );

        writePortableHeader(output, header);

        std::size_t burning = 0;

        for (std::size_t r = 0; r < grid.rows(); ++r) {

            for (std::size_t c = 0; c < grid.cols(); ++c) {

                const auto state = grid.at(r, c);

                if (state == CellState::Burning) {

                    ++burning;
                }

                writePortableScalar(

                    output,

                    static_cast<std::uint8_t>(state)
                );
            }
        }

        portableRequire(
            burning == ignitions.size(),
            "Historical ignition count mismatch"
        );

        for (const auto& cell : geography.environment) {

            writePortableScalar(output, cell.fuel);
        }

        for (const auto& cell : geography.environment) {

            writePortableScalar(
                output,
                cell.elevation_m
            );
        }

        output.close();

        portableRequire(
            static_cast<bool>(output),
            "Portable grid finalization failed"
        );

        std::ifstream verification(
            argv[5],
            std::ios::binary
        );

        const auto restored =
            readPortableHeader(verification);

        portableRequire(
            restored.rows == header.rows &&
            restored.cols == header.cols &&
            restored.pixel_width == header.pixel_width &&
            restored.pixel_height == header.pixel_height,
            "Portable grid header read-back mismatch"
        );

        // Verify every exported value.

        for (std::size_t r = 0; r < grid.rows(); ++r) {

            for (std::size_t c = 0; c < grid.cols(); ++c) {

                portableRequire(

                    readPortableScalar<std::uint8_t>(
                        verification
                    ) ==
                    static_cast<std::uint8_t>(
                        grid.at(r, c)
                    ),

                    "Portable fire-state mismatch"
                );
            }
        }

        for (const auto& cell : geography.environment) {

            portableRequire(

                readPortableScalar<std::uint8_t>(
                    verification
                ) == cell.fuel,

                "Portable fuel mismatch"
            );
        }

        for (const auto& cell : geography.environment) {

            const auto restored_elevation =
                readPortableScalar<double>(
                    verification
                );

            portableRequire(

                restored_elevation == cell.elevation_m ||

                (
                    std::isnan(restored_elevation) &&
                    std::isnan(cell.elevation_m)
                ),

                "Portable elevation mismatch"
            );
        }

        std::cout

            << "[PASS] Complete geographical read-back\n"

            << "Rows: " << header.rows << '\n'

            << "Columns: " << header.cols << '\n'

            << "Cells: " << header.cells() << '\n'

            << "Pixel width: "
            << header.pixel_width << '\n'

            << "Pixel height: "
            << header.pixel_height << '\n'

            << "Initial ignitions: " << burning << '\n'

            << "File bytes: "
            << header.fileBytes() << '\n'

            << "PORTABLE GRID EXPORT PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr

            << "ERROR: " << error.what() << '\n';

        return 1;
    }
}
