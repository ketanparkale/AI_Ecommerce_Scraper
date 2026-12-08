using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ProductIntelligence.Infrastructure.Data.Migrations
{
    /// <inheritdoc />
    public partial class FixProductWatchDeleteBehavior : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches");

            migrationBuilder.AddForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches",
                column: "ProductId",
                principalTable: "Products",
                principalColumn: "Id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches");

            migrationBuilder.AddForeignKey(
                name: "FK_ProductWatches_Products_ProductId",
                table: "ProductWatches",
                column: "ProductId",
                principalTable: "Products",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }
    }
}
